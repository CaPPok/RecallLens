"""Django Admin for recall data management (T3.05).

- `Product`, `RecallNotice`, `RecallRecord`: managed by `DataAdmin` / superusers.
- `ImportRun`, `DatasetState`: strictly read-only.
- Every mutation to `RecallRecord` that changes matching data recomputes derived
  columns via repo normalization (R1) and bumps `DatasetState.version` in the
  same `transaction.atomic()` (R6).
- Moving a `review` record into `clean` is only allowed through the controlled
  "Duyệt đưa vào clean" action, which checks business rules and requires
  `recalls.approve_recallrecord`.
"""
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.admin.options import ActionLocation
from django.core.exceptions import ValidationError
from django.db import transaction

from .columns import CSV_COLUMNS
from .models import DatasetState, ImportRun, Product, RecallNotice, RecallRecord
from .services import (
    approve_review_record,
    recompute_derived_fields,
    sync_record_relations,
    validate_record_business_rules,
)

DERIVED_READONLY_FIELDS = (
    'product_key', 'batch_key', 'batch_candidate_key', 'manufacturer_key', 'package_key',
    'manufacture_date_norm', 'manufacture_date_state',
    'expiry_date_norm', 'expiry_date_state',
    'notice_date_norm', 'notice_date_state', 'notice_month_norm',
    'batch_length', 'leading_zero', 'date_order_issue', 'mfg_after_notice',
    'matching_eligible_clean',
)


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class RecallRecordAdminForm(forms.ModelForm):
    class Meta:
        model = RecallRecord
        exclude = ('product', 'notice')

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk:
            original_group = (
                RecallRecord.objects.filter(pk=self.instance.pk)
                .values_list('source_group', flat=True)
                .first()
            )
            new_group = cleaned.get('source_group', original_group)
            if original_group == RecallRecord.GROUP_REVIEW and new_group == RecallRecord.GROUP_CLEAN:
                raise ValidationError(
                    'Không thể đổi trực tiếp nhóm review sang clean trên form; '
                    'hãy dùng thao tác "Duyệt đưa vào clean".'
                )

        # Build an unsaved candidate instance to run business-rule checks before DB writes.
        candidate = RecallRecord(**{
            col: cleaned.get(col, getattr(self.instance, col, ''))
            for col in CSV_COLUMNS
        })
        candidate.source_group = cleaned.get('source_group', self.instance.source_group)
        candidate.review_status = cleaned.get('review_status', self.instance.review_status)
        errors = validate_record_business_rules(candidate)
        if errors:
            raise ValidationError(errors)
        return cleaned


def _matching_snapshot(record: RecallRecord) -> tuple:
    return (
        record.source_group,
        record.review_status,
        record.is_active,
        *(getattr(record, col) for col in CSV_COLUMNS),
    )


def _log_admin_change(request, obj, message: str) -> None:
    if not getattr(request, 'user', None) or not request.user.is_authenticated:
        return
    LogEntry.objects.log_actions(
        user_id=request.user.pk,
        queryset=type(obj).objects.filter(pk=obj.pk),
        action_flag=CHANGE,
        change_message=message,
        single_object=True,
    )


@admin.register(RecallRecord)
class RecallRecordAdmin(admin.ModelAdmin):
    form = RecallRecordAdminForm
    list_display = (
        'record_id', 'product_name', 'batch_number', 'source_group',
        'review_status', 'is_active', 'recall_scope', 'document_number',
    )
    list_filter = ('source_group', 'review_status', 'is_active', 'recall_scope')
    search_fields = ('record_id', 'product_name', 'batch_number', 'document_number')
    readonly_fields = ('version', 'created_at', 'updated_at', *DERIVED_READONLY_FIELDS)
    actions = ('deactivate_records', 'activate_records', 'approve_to_clean')

    def get_actions(self, request, action_location=ActionLocation.CHANGE_LIST):
        actions = super().get_actions(request, action_location=action_location)
        if not (
            request.user.has_perm('recalls.approve_recallrecord')
            and request.user.has_perm('recalls.change_recallrecord')
        ):
            actions.pop('approve_to_clean', None)
        return actions

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            previous = None
            if change:
                previous = RecallRecord.objects.select_for_update().get(pk=obj.pk)
                previous_snap = _matching_snapshot(previous)
            else:
                previous_snap = None

            recompute_derived_fields(obj)
            matching_changed = (not change) or (_matching_snapshot(obj) != previous_snap)
            if change and matching_changed:
                obj.version = previous.version + 1
            sync_record_relations(obj)
            super().save_model(request, obj, form, change)
            if matching_changed:
                DatasetState.bump()

    def delete_model(self, request, obj):
        with transaction.atomic():
            super().delete_model(request, obj)
            DatasetState.bump()

    def delete_queryset(self, request, queryset):
        with transaction.atomic():
            deleted_count = queryset.count()
            super().delete_queryset(request, queryset)
            if deleted_count > 0:
                DatasetState.bump()

    @admin.action(description='Vô hiệu hóa hồ sơ đã chọn', permissions=['change'])
    def deactivate_records(self, request, queryset):
        changed = []
        with transaction.atomic():
            for rec in queryset.select_for_update().filter(is_active=True):
                rec.is_active = False
                rec.version += 1
                rec.save(update_fields=['is_active', 'version', 'updated_at'])
                _log_admin_change(request, rec, 'Vô hiệu hóa hồ sơ (is_active=False)')
                changed.append(rec.record_id)
            if changed:
                DatasetState.bump()
        if changed:
            self.message_user(request, f'Đã vô hiệu hóa {len(changed)} hồ sơ.', messages.SUCCESS)
        else:
            self.message_user(request, 'Không có hồ sơ đang hoạt động nào để vô hiệu hóa.', messages.INFO)

    @admin.action(description='Kích hoạt hồ sơ đã chọn', permissions=['change'])
    def activate_records(self, request, queryset):
        changed = []
        skipped_ambiguous = []
        with transaction.atomic():
            for rec in queryset.select_for_update():
                if (
                    rec.source_group == RecallRecord.GROUP_REVIEW
                    or rec.review_status in (RecallRecord.REVIEW_NEEDED, RecallRecord.REVIEW_REJECTED)
                ):
                    skipped_ambiguous.append(rec.record_id)
                    continue
                if not rec.is_active:
                    rec.is_active = True
                    rec.version += 1
                    rec.save(update_fields=['is_active', 'version', 'updated_at'])
                    _log_admin_change(request, rec, 'Kích hoạt hồ sơ (is_active=True)')
                    changed.append(rec.record_id)
            if changed:
                DatasetState.bump()
        if changed:
            self.message_user(request, f'Đã kích hoạt {len(changed)} hồ sơ.', messages.SUCCESS)
        if skipped_ambiguous:
            self.message_user(
                request,
                f'Bỏ qua {len(skipped_ambiguous)} hồ sơ mơ hồ/nhóm review chưa duyệt: '
                f'{", ".join(skipped_ambiguous[:10])}.',
                messages.WARNING,
            )
        if not changed and not skipped_ambiguous:
            self.message_user(request, 'Không có hồ sơ cần kích hoạt.', messages.INFO)

    @admin.action(description='Duyệt đưa vào clean')
    def approve_to_clean(self, request, queryset):
        if not (
            request.user.has_perm('recalls.approve_recallrecord')
            and request.user.has_perm('recalls.change_recallrecord')
        ):
            self.message_user(request, 'Bạn không có quyền duyệt hồ sơ đưa vào clean.', messages.ERROR)
            return

        approved = []
        rejected = []
        with transaction.atomic():
            for rec in queryset.select_for_update():
                ok, errs = approve_review_record(rec)
                if ok:
                    _log_admin_change(request, rec, 'Duyệt đưa hồ sơ review vào clean')
                    approved.append(rec.record_id)
                else:
                    rejected.append((rec.record_id, '; '.join(errs)))
            if approved:
                DatasetState.bump()

        if approved:
            self.message_user(
                request,
                f'Đã duyệt đưa {len(approved)} hồ sơ vào nhóm clean và tăng phiên bản dữ liệu.',
                messages.SUCCESS,
            )
        for rid, reason in rejected:
            self.message_user(request, f'Từ chối duyệt {rid}: {reason}', messages.ERROR)


@admin.register(ImportRun)
class ImportRunAdmin(ReadOnlyAdmin):
    list_display = ('finished_at', 'status', 'version_before', 'version_after', 'data_dir')
    list_filter = ('status',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('product_name', 'manufacturer', 'package_size', 'brand')
    search_fields = ('product_name', 'manufacturer', 'brand')


@admin.register(RecallNotice)
class RecallNoticeAdmin(admin.ModelAdmin):
    list_display = ('recall_id', 'document_number', 'issuing_authority', 'notice_date', 'recall_type')
    list_filter = ('recall_type',)
    search_fields = ('recall_id', 'document_number', 'issuing_authority')


@admin.register(DatasetState)
class DatasetStateAdmin(ReadOnlyAdmin):
    list_display = ('snapshot_label', 'version', 'updated_at')
