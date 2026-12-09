"""Admin registration. Read-only until T3.05 adds controlled edits that bump DatasetState.version.

Editing records here before T3.05 would change matching data without a version bump,
so every model is view-only for now. Data changes go through `import_recalls`.
"""
from django.contrib import admin

from .models import DatasetState, ImportRun, Product, RecallNotice, RecallRecord


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RecallRecord)
class RecallRecordAdmin(ReadOnlyAdmin):
    list_display = ('record_id', 'product_name', 'batch_number', 'source_group', 'review_status',
                    'is_active', 'recall_scope', 'document_number')
    list_filter = ('source_group', 'review_status', 'is_active', 'recall_scope')
    search_fields = ('record_id', 'product_name', 'batch_number', 'document_number')


@admin.register(ImportRun)
class ImportRunAdmin(ReadOnlyAdmin):
    list_display = ('finished_at', 'status', 'version_before', 'version_after', 'data_dir')
    list_filter = ('status',)


@admin.register(Product)
class ProductAdmin(ReadOnlyAdmin):
    list_display = ('product_name', 'manufacturer', 'package_size')
    search_fields = ('product_name', 'manufacturer')


@admin.register(RecallNotice)
class RecallNoticeAdmin(ReadOnlyAdmin):
    list_display = ('recall_id', 'document_number', 'issuing_authority', 'notice_date')
    search_fields = ('recall_id', 'document_number')


admin.site.register(DatasetState, ReadOnlyAdmin)
