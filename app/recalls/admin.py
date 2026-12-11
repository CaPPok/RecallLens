"""Django Admin for recall data management (T3.05, ADM-16..ADM-21).

- `Product`, `RecallNotice`, `RecallRecord`: edited by DataEditor / DataAdmin. Hard delete
  is superuser-only (ADM-17); everyone else deactivates records instead.
- `ImportRun`, `DatasetState`, `AuditEntry`: strictly read-only.
- Every mutation that changes matching data recomputes derived columns with the repo
  normalization (R1) and bumps `DatasetState.version` in the same `transaction.atomic()` (R6).
- Edits to a Product or RecallNotice are pushed down to every linked RecallRecord (ADM-16).
- Every change writes an `AuditEntry` with actor, time, reason and before/after values (ADM-19).
- Moving a `review` record into `clean` only happens through the "Duyệt đưa vào clean"
  action: it needs `recalls.approve_recallrecord` and a reviewer other than the person who
  created or edited the record (four-eyes rule, ADM-21).
- CSV import through the browser: upload, dry-run preview, explicit confirm (ADM-18).
"""
from urllib.parse import urlparse

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.admin.options import ActionLocation
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html, format_html_join

from src.utils.data_utils import iso_date

from . import web_import
from .audit import authored_by, diff, log_change, snapshot
from .columns import CSV_COLUMNS
from .importer import FatalImportError, apply_plan, build_plan, diff_against_db
from .models import AuditEntry, DatasetState, ImportRun, Product, RecallNotice, RecallRecord
from .services import (
    NOTICE_SYNC_FIELDS,
    PRODUCT_SYNC_FIELDS,
    apply_related_values,
    approve_review_record,
    matching_snapshot,
    product_identity,
    recompute_derived_fields,
    related_value_errors,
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

REASON_REQUIRED = 'Ghi lý do thay đổi (lưu vào nhật ký thay đổi).'


def _reason_field():
    return forms.CharField(
        label='Lý do thay đổi', required=False, max_length=1000,
        widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
        help_text='Bắt buộc khi sửa bản ghi đã có. Lưu vào nhật ký thay đổi cùng giá trị trước và sau.')


def _require_reason(form):
    """On edit, a reason is required when any real field changed."""
    if not form.instance.pk:
        return
    changed = [f for f in form.changed_data if f != 'change_reason']
    if changed and not (form.cleaned_data.get('change_reason') or '').strip():
        form.add_error('change_reason', REASON_REQUIRED)


def _reason(form, default: str) -> str:
    return (form.cleaned_data.get('change_reason') or '').strip() or default


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class SuperuserDeleteMixin:
    """ADM-17: hard delete only for superusers; others deactivate records instead."""

    def has_delete_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser


def _log_admin_change(request, obj, message: str) -> None:
    """Django's built-in admin history (kept alongside AuditEntry)."""
    if not getattr(request, 'user', None) or not request.user.is_authenticated:
        return
    LogEntry.objects.log_actions(
        user_id=request.user.pk,
        queryset=type(obj).objects.filter(pk=obj.pk),
        action_flag=CHANGE,
        change_message=message,
        single_object=True,
    )


def _sync_records(request, queryset, values: dict, reason: str, source: str) -> int:
    """Push Product/RecallNotice values to linked records (ADM-16). Caller owns atomic()."""
    changed = []
    for rec in queryset.select_for_update():
        before = snapshot(rec)
        if apply_related_values(rec, values):
            rec.version += 1
            rec.save()
            changed.append((rec, *diff(before, snapshot(rec))))
    if changed:
        DatasetState.bump()
    for rec, b, a in changed:
        log_change(request.user, AuditEntry.SYNC, rec, reason=f'{source}: {reason}', before=b, after=a)
    return len(changed)


# --------------------------------------------------------------------------- RecallRecord

class RecallRecordAdminForm(forms.ModelForm):
    change_reason = _reason_field()
    # Optimistic lock (audit ADM-12): the record version the editor saw when opening the form.
    expected_version = forms.IntegerField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = RecallRecord
        exclude = ('product', 'notice')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['expected_version'].initial = self.instance.version

    def clean(self):
        cleaned = super().clean()
        _require_reason(self)
        original = None
        if self.instance.pk:
            original = (RecallRecord.objects.filter(pk=self.instance.pk)
                        .values('source_group', 'review_status', 'version').first())
            if original and cleaned.get('expected_version') != original['version']:
                raise ValidationError(
                    'Hồ sơ đã được người khác sửa sau khi bạn mở trang (phiên bản '
                    f'{original["version"]}). Mở lại hồ sơ để xem bản mới rồi sửa lại.')
        original_group = original['source_group'] if original else None
        new_group = cleaned.get('source_group', original_group)
        # Matching-eligible clean rows only come from an approved review row (four-eyes, ADM-21):
        # no new clean row and no move from review or supplement into clean on the form.
        if new_group == RecallRecord.GROUP_CLEAN and original_group != RecallRecord.GROUP_CLEAN:
            raise ValidationError(
                'Không thể đưa hồ sơ vào nhóm clean trên form; tạo hoặc giữ ở nhóm review rồi '
                'dùng thao tác "Duyệt đưa vào clean".'
            )
        original_status = original['review_status'] if original else RecallRecord.REVIEW_NOT_REQUIRED
        new_status = cleaned.get('review_status', original_status)
        if new_status == RecallRecord.REVIEW_APPROVED and original_status != RecallRecord.REVIEW_APPROVED:
            self.add_error('review_status', 'Trạng thái "Đã duyệt" chỉ được đặt bằng thao tác "Duyệt đưa vào clean".')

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


@admin.register(RecallRecord)
class RecallRecordAdmin(SuperuserDeleteMixin, admin.ModelAdmin):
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
        if not request.user.has_perm('recalls.approve_recallrecord'):
            actions.pop('approve_to_clean', None)
        return actions

    def save_model(self, request, obj, form, change):
        reason = _reason(form, 'Thêm mới qua Admin' if not change else '')
        with transaction.atomic():
            before = {}
            previous_snap = None
            if change:
                previous = RecallRecord.objects.select_for_update().get(pk=obj.pk)
                previous_snap = matching_snapshot(previous)
                before = snapshot(previous)

            recompute_derived_fields(obj)
            matching_changed = (not change) or (matching_snapshot(obj) != previous_snap)
            if change and matching_changed:
                obj.version = previous.version + 1
            sync_record_relations(obj)
            super().save_model(request, obj, form, change)
            if matching_changed:
                DatasetState.bump()
            if change:
                b, a = diff(before, snapshot(obj))
                if b or a:
                    log_change(request.user, AuditEntry.UPDATE, obj, reason=reason, before=b, after=a)
            else:
                log_change(request.user, AuditEntry.CREATE, obj, reason=reason, after=snapshot(obj))

    def delete_model(self, request, obj):
        with transaction.atomic():
            before = snapshot(obj)
            log_obj = RecallRecord(pk=obj.pk, record_id=obj.record_id, product_name=obj.product_name)
            super().delete_model(request, obj)
            DatasetState.bump()
            log_change(request.user, AuditEntry.DELETE, log_obj, reason='Xóa qua Admin', before=before)

    def delete_queryset(self, request, queryset):
        with transaction.atomic():
            rows = [(RecallRecord(pk=r.pk, record_id=r.record_id, product_name=r.product_name), snapshot(r))
                    for r in queryset]
            super().delete_queryset(request, queryset)
            if rows:
                DatasetState.bump()
            for log_obj, before in rows:
                log_change(request.user, AuditEntry.DELETE, log_obj, reason='Xóa hàng loạt qua Admin',
                           before=before)

    def _set_active(self, request, queryset, active: bool):
        changed = []
        skipped_ambiguous = []
        with transaction.atomic():
            for rec in queryset.select_for_update():
                if active and (
                    rec.source_group == RecallRecord.GROUP_REVIEW
                    or rec.review_status in (RecallRecord.REVIEW_NEEDED, RecallRecord.REVIEW_REJECTED)
                ):
                    skipped_ambiguous.append(rec.record_id)
                    continue
                if rec.is_active != active:
                    rec.is_active = active
                    rec.version += 1
                    rec.save(update_fields=['is_active', 'version', 'updated_at'])
                    changed.append(rec)
            if changed:
                DatasetState.bump()
            action = AuditEntry.ACTIVATE if active else AuditEntry.DEACTIVATE
            label = 'Kích hoạt hồ sơ (is_active=True)' if active else 'Vô hiệu hóa hồ sơ (is_active=False)'
            for rec in changed:
                _log_admin_change(request, rec, label)
                log_change(request.user, action, rec, reason=label,
                           before={'is_active': not active}, after={'is_active': active})
        return changed, skipped_ambiguous

    @admin.action(description='Vô hiệu hóa hồ sơ đã chọn', permissions=['change'])
    def deactivate_records(self, request, queryset):
        changed, _ = self._set_active(request, queryset, False)
        if changed:
            self.message_user(request, f'Đã vô hiệu hóa {len(changed)} hồ sơ.', messages.SUCCESS)
        else:
            self.message_user(request, 'Không có hồ sơ đang hoạt động nào để vô hiệu hóa.', messages.INFO)

    @admin.action(description='Kích hoạt hồ sơ đã chọn', permissions=['change'])
    def activate_records(self, request, queryset):
        changed, skipped_ambiguous = self._set_active(request, queryset, True)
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
        if not request.user.has_perm('recalls.approve_recallrecord'):
            self.message_user(request, 'Bạn không có quyền duyệt hồ sơ đưa vào clean.', messages.ERROR)
            return

        approved = []
        rejected = []
        with transaction.atomic():
            for rec in queryset.select_for_update():
                if authored_by(rec, request.user):
                    rejected.append((rec.record_id, 'bạn đã tạo hoặc sửa hồ sơ này; cần một người khác '
                                                    'duyệt (nguyên tắc bốn mắt).'))
                    continue
                before = snapshot(rec)
                ok, errs = approve_review_record(rec)
                if ok:
                    approved.append((rec, *diff(before, snapshot(rec))))
                else:
                    rejected.append((rec.record_id, '; '.join(errs)))
            if approved:
                DatasetState.bump()
            for rec, b, a in approved:
                _log_admin_change(request, rec, 'Duyệt đưa hồ sơ review vào clean')
                log_change(request.user, AuditEntry.APPROVE, rec,
                           reason='Duyệt đưa hồ sơ review vào clean', before=b, after=a)

        if approved:
            self.message_user(
                request,
                f'Đã duyệt đưa {len(approved)} hồ sơ vào nhóm clean và tăng phiên bản dữ liệu.',
                messages.SUCCESS,
            )
        for rid, reason in rejected:
            self.message_user(request, f'Từ chối duyệt {rid}: {reason}', messages.ERROR)


# --------------------------------------------------------------------------- Product

class ProductAdminForm(forms.ModelForm):
    change_reason = _reason_field()

    class Meta:
        model = Product
        fields = PRODUCT_SYNC_FIELDS

    def clean(self):
        cleaned = super().clean()
        _require_reason(self)
        name = (cleaned.get('product_name') or '').strip()
        if not name:
            self.add_error('product_name', 'Bắt buộc có tên sản phẩm.')
            return cleaned
        keys = product_identity(name, cleaned.get('manufacturer', ''), cleaned.get('package_size', ''))
        duplicate = Product.objects.filter(**keys).exclude(pk=self.instance.pk).first()
        if duplicate:
            raise ValidationError(
                f'Trùng định danh (tên, nhà sản xuất, quy cách) với sản phẩm #{duplicate.pk} '
                f'"{duplicate}". Không gộp tự động: sửa từng hồ sơ thu hồi nếu thực sự là một sản phẩm.')
        if self.instance.pk:
            values = {f: cleaned.get(f, '') for f in PRODUCT_SYNC_FIELDS if f in self.changed_data}
            if values:
                errors = related_value_errors(list(RecallRecord.objects.filter(product=self.instance)), values)
                if errors:
                    raise ValidationError(errors[:10])
        return cleaned


@admin.register(Product)
class ProductAdmin(SuperuserDeleteMixin, admin.ModelAdmin):
    form = ProductAdminForm
    list_display = ('product_name', 'manufacturer', 'package_size', 'brand', 'record_count')
    search_fields = ('product_name', 'manufacturer', 'brand')
    readonly_fields = ('product_key', 'manufacturer_key', 'package_key')

    @admin.display(description='Số hồ sơ')
    def record_count(self, obj):
        return obj.records.count()

    def save_model(self, request, obj, form, change):
        reason = _reason(form, 'Thêm mới qua Admin' if not change else '')
        with transaction.atomic():
            for key, value in product_identity(obj.product_name, obj.manufacturer, obj.package_size).items():
                setattr(obj, key, value)
            before = snapshot(Product.objects.select_for_update().get(pk=obj.pk)) if change else {}
            super().save_model(request, obj, form, change)
            synced = 0
            if change:
                values = {f: getattr(obj, f) for f in PRODUCT_SYNC_FIELDS if f in form.changed_data}
                if values:
                    synced = _sync_records(request, RecallRecord.objects.filter(product=obj), values,
                                           reason, f'Sửa sản phẩm #{obj.pk}')
                b, a = diff(before, snapshot(obj))
                if b or a:
                    log_change(request.user, AuditEntry.UPDATE, obj, reason=reason, before=b, after=a)
            else:
                log_change(request.user, AuditEntry.CREATE, obj, reason=reason, after=snapshot(obj))
        if synced:
            self.message_user(request, f'Đã đồng bộ {synced} hồ sơ thu hồi; phiên bản dữ liệu đã tăng.',
                              messages.SUCCESS)

    def delete_model(self, request, obj):
        with transaction.atomic():
            before, pk, label = snapshot(obj), obj.pk, str(obj)
            super().delete_model(request, obj)
            log_change(request.user, AuditEntry.DELETE, None, reason='Xóa qua Admin', before=before,
                       model_name='product', object_id=str(pk), object_repr=label)


# --------------------------------------------------------------------------- RecallNotice

class RecallNoticeAdminForm(forms.ModelForm):
    change_reason = _reason_field()

    class Meta:
        model = RecallNotice
        fields = ('recall_id', *NOTICE_SYNC_FIELDS)

    def clean(self):
        cleaned = super().clean()
        _require_reason(self)
        if not self.instance.pk and not (cleaned.get('recall_id') or '').strip():
            self.add_error('recall_id', 'Bắt buộc có recall_id.')
        url = (cleaned.get('source_url') or '').strip()
        parsed = urlparse(url)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc:
            self.add_error('source_url', 'source_url phải là URL http:// hoặc https:// hợp lệ.')
        raw_date = (cleaned.get('notice_date') or '').strip()
        if raw_date and not iso_date(raw_date):
            self.add_error('notice_date', 'Ngày thông báo phải có dạng YYYY-MM-DD.')
        if self.instance.pk and not self.errors:
            values = {f: cleaned.get(f, '') for f in NOTICE_SYNC_FIELDS if f in self.changed_data}
            if values:
                errors = related_value_errors(list(RecallRecord.objects.filter(notice=self.instance)), values)
                if errors:
                    raise ValidationError(errors[:10])
        return cleaned


@admin.register(RecallNotice)
class RecallNoticeAdmin(SuperuserDeleteMixin, admin.ModelAdmin):
    form = RecallNoticeAdminForm
    list_display = ('recall_id', 'document_number', 'issuing_authority', 'notice_date', 'recall_type',
                    'record_count')
    list_filter = ('recall_type',)
    search_fields = ('recall_id', 'document_number', 'issuing_authority')

    @admin.display(description='Số hồ sơ')
    def record_count(self, obj):
        return obj.records.count()

    def get_readonly_fields(self, request, obj=None):
        # recall_id links records to the notice; changing it would orphan the source reference.
        return ('recall_id',) if obj else ()

    def save_model(self, request, obj, form, change):
        reason = _reason(form, 'Thêm mới qua Admin' if not change else '')
        with transaction.atomic():
            before = snapshot(RecallNotice.objects.select_for_update().get(pk=obj.pk)) if change else {}
            super().save_model(request, obj, form, change)
            synced = 0
            if change:
                values = {f: getattr(obj, f) for f in NOTICE_SYNC_FIELDS if f in form.changed_data}
                if values:
                    synced = _sync_records(request, RecallRecord.objects.filter(notice=obj), values,
                                           reason, f'Sửa văn bản {obj.recall_id}')
                b, a = diff(before, snapshot(obj))
                if b or a:
                    log_change(request.user, AuditEntry.UPDATE, obj, reason=reason, before=b, after=a)
            else:
                log_change(request.user, AuditEntry.CREATE, obj, reason=reason, after=snapshot(obj))
        if synced:
            self.message_user(request, f'Đã đồng bộ {synced} hồ sơ thu hồi; phiên bản dữ liệu đã tăng.',
                              messages.SUCCESS)

    def delete_model(self, request, obj):
        with transaction.atomic():
            before, pk, label = snapshot(obj), obj.pk, str(obj)
            super().delete_model(request, obj)
            log_change(request.user, AuditEntry.DELETE, None, reason='Xóa qua Admin', before=before,
                       model_name='recallnotice', object_id=str(pk), object_repr=label)


# --------------------------------------------------------------------------- ImportRun + web import

class ImportUploadForm(forms.Form):
    clean_file = forms.FileField(label='recall_batch_clean.csv')
    review_file = forms.FileField(label='recall_batch_review.csv')
    supplement_file = forms.FileField(label='recall_supplement.csv')

    FIELD_GROUPS = (('clean', 'clean_file'), ('review', 'review_file'), ('supplement', 'supplement_file'))

    def clean(self):
        cleaned = super().clean()
        for _, name in self.FIELD_GROUPS:
            upload = cleaned.get(name)
            if upload is None:
                continue
            if not upload.name.lower().endswith('.csv'):
                self.add_error(name, 'Chỉ nhận tệp .csv.')
            elif upload.size > web_import.MAX_UPLOAD_BYTES:
                self.add_error(name, 'Tệp lớn hơn 5 MB.')
        return cleaned

    def files_by_group(self) -> dict:
        return {group: self.cleaned_data[name] for group, name in self.FIELD_GROUPS}


class ImportConfirmForm(forms.Form):
    token = forms.CharField(widget=forms.HiddenInput)
    backup = forms.BooleanField(label='Sao lưu CSDL trước khi ghi', required=False, initial=True)
    reason = forms.CharField(label='Lý do nhập', max_length=1000,
                             widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}))


@admin.register(ImportRun)
class ImportRunAdmin(ReadOnlyAdmin):
    list_display = ('finished_at', 'status', 'totals_summary', 'version_before', 'version_after', 'data_dir')
    list_filter = ('status',)
    change_list_template = 'admin/recalls/importrun/change_list.html'

    @admin.display(description='Kết quả')
    def totals_summary(self, obj):
        totals = (obj.counts or {}).get('totals') or {}
        if not totals:
            return '—'
        return (f'tạo {totals.get("created", 0)}, cập nhật {totals.get("updated", 0)}, '
                f'không đổi {totals.get("unchanged", 0)}, xung đột {totals.get("group_conflict", 0)}')

    def get_urls(self):
        return [
            path('upload/', self.admin_site.admin_view(self.upload_view), name='recalls_importrun_upload'),
            *super().get_urls(),
        ]

    def _context(self, request, **extra):
        return {**self.admin_site.each_context(request), 'opts': self.model._meta,
                'title': 'Nhập CSV hồ sơ thu hồi', **extra}

    def _render_upload(self, request, form):
        return TemplateResponse(request, 'admin/recalls/importrun/upload.html',
                                self._context(request, form=form))

    def _render_preview(self, request, folder, confirm_form, plan=None):
        plan = plan or build_plan(folder)
        state = DatasetState.current()
        preview = diff_against_db(plan)
        files = [{'name': name, **counts} for name, counts in plan.counts.items()]
        return TemplateResponse(request, 'admin/recalls/importrun/preview.html', self._context(
            request, plan=plan, files=files, preview=preview, confirm_form=confirm_form,
            errors=plan.errors[:100], error_count=len(plan.errors),
            version_now=state.version if state else 0,
            would_bump=preview['created'] + preview['updated'] > 0))

    def upload_view(self, request):
        if not request.user.has_perm('recalls.import_via_web'):
            raise PermissionDenied
        web_import.purge_stale()
        changelist = reverse('admin:recalls_importrun_changelist')
        upload_url = reverse('admin:recalls_importrun_upload')

        if request.method != 'POST':
            return self._render_upload(request, ImportUploadForm())

        step = request.POST.get('step')
        if step == 'preview':
            form = ImportUploadForm(request.POST, request.FILES)
            if not form.is_valid():
                return self._render_upload(request, form)
            previous = request.session.pop(web_import.SESSION_KEY, None)
            if previous:
                web_import.discard(previous.get('token', ''))
            token, folder = web_import.save_uploads(form.files_by_group())
            try:
                plan = build_plan(folder)
            except FatalImportError as exc:
                web_import.discard(token)
                form.add_error(None, web_import.public_message(exc, folder))
                return self._render_upload(request, form)
            state = DatasetState.current()
            request.session[web_import.SESSION_KEY] = {
                'token': token, 'version': state.version if state else 0,
                'names': {g: f.name for g, f in form.files_by_group().items()},
            }
            confirm = ImportConfirmForm(initial={'token': token, 'backup': True})
            return self._render_preview(request, folder, confirm, plan)

        if step not in ('confirm', 'cancel'):
            return HttpResponseRedirect(upload_url)

        pending = request.session.get(web_import.SESSION_KEY) or {}
        token = request.POST.get('token', '')
        if not pending or pending.get('token') != token:
            # A token from another tab or session: touch neither this session's pending
            # preview nor anyone's files (audit WEB-06, WEB-07).
            self.message_user(request, 'Phiên nhập đã hết hạn hoặc không hợp lệ; hãy tải tệp lên lại.',
                              messages.ERROR)
            return HttpResponseRedirect(upload_url)
        folder = web_import.folder_for(token)
        if folder is None:
            request.session.pop(web_import.SESSION_KEY, None)
            self.message_user(request, 'Phiên nhập đã hết hạn hoặc không hợp lệ; hãy tải tệp lên lại.',
                              messages.ERROR)
            return HttpResponseRedirect(upload_url)

        if step == 'cancel':
            request.session.pop(web_import.SESSION_KEY, None)
            web_import.discard(token)
            self.message_user(request, 'Đã hủy, không ghi gì vào CSDL; tệp tạm đã xóa.', messages.INFO)
            return HttpResponseRedirect(changelist)

        confirm = ImportConfirmForm(request.POST)
        if not confirm.is_valid():
            return self._render_preview(request, folder, confirm)

        state = DatasetState.current()
        if (state.version if state else 0) != pending.get('version'):
            request.session.pop(web_import.SESSION_KEY, None)
            web_import.discard(token)
            self.message_user(request, 'Dữ liệu đã thay đổi sau khi xem trước; hãy tải tệp lên và xem trước lại.',
                              messages.ERROR)
            return HttpResponseRedirect(upload_url)

        names = ', '.join(pending.get('names', {}).values())
        try:
            run = apply_plan(build_plan(folder), backup=confirm.cleaned_data['backup'], actor=request.user,
                             reason=confirm.cleaned_data['reason'],
                             source_label=f'Tải lên qua Admin bởi {request.user.get_username()}: {names}')
        except FatalImportError as exc:
            self.message_user(request, web_import.public_message(exc, folder), messages.ERROR)
            return HttpResponseRedirect(changelist)
        finally:
            request.session.pop(web_import.SESSION_KEY, None)
            web_import.discard(token)

        totals = run.counts['totals']
        self.message_user(
            request,
            f'Đã nhập: tạo mới {totals["created"]}, cập nhật {totals["updated"]}, không đổi {totals["unchanged"]}, '
            f'xung đột nhóm {totals["group_conflict"]}. Phiên bản {run.version_before} → {run.version_after}.',
            messages.SUCCESS)
        return HttpResponseRedirect(reverse('admin:recalls_importrun_change', args=[run.pk]))


# --------------------------------------------------------------------------- read-only models

@admin.register(DatasetState)
class DatasetStateAdmin(ReadOnlyAdmin):
    list_display = ('snapshot_label', 'version', 'updated_at')


def _values_table(values: dict):
    if not values:
        return '—'
    rows = format_html_join('', '<tr><th>{}</th><td>{}</td></tr>', ((k, v) for k, v in values.items()))
    return format_html('<table>{}</table>', rows)


@admin.register(AuditEntry)
class AuditEntryAdmin(ReadOnlyAdmin):
    list_display = ('created_at', 'actor_username', 'action', 'model_name', 'record_id', 'object_repr',
                    'dataset_version', 'short_reason')
    list_filter = ('action', 'model_name')
    search_fields = ('record_id', 'object_repr', 'actor_username', 'reason')
    date_hierarchy = 'created_at'
    fields = ('created_at', 'actor_username', 'action', 'model_name', 'object_id', 'record_id',
              'object_repr', 'dataset_version', 'reason', 'before_table', 'after_table')
    readonly_fields = fields

    @admin.display(description='Lý do')
    def short_reason(self, obj):
        return (obj.reason[:80] + '…') if len(obj.reason) > 80 else obj.reason

    @admin.display(description='Trước')
    def before_table(self, obj):
        return _values_table(obj.before)

    @admin.display(description='Sau')
    def after_table(self, obj):
        return _values_table(obj.after)
