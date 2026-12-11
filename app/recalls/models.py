"""Recall data models (T3.03). Schema documented in docs/DATA_SCHEMA.md.

Contract v0.2:
- R1: derived `*_key`, `*_norm` columns are stored exactly as in the CSV.
- R2: batch numbers are CharField, never integers.
- R3: every CSV column is a non-null text field defaulting to "".
- R4: source `record_id` is unique and is the upsert key; Django ids stay internal.
- R6: `DatasetState.version` is an increasing integer.
"""
from django.conf import settings
from django.db import models, transaction


def _code(max_length=255, **kwargs):
    return models.CharField(max_length=max_length, blank=True, default='', **kwargs)


def _text(**kwargs):
    return models.TextField(blank=True, default='', **kwargs)


class Product(models.Model):
    """Product identity derived from records: same product_key + manufacturer_key + package_key."""
    product_key = _code(500)
    manufacturer_key = _code(500)
    package_key = _code(255)
    product_name = _text()
    brand = _text()
    product_category = _text()
    manufacturer = _text()
    package_size = _text()

    class Meta:
        verbose_name = 'sản phẩm'
        verbose_name_plural = 'sản phẩm'
        constraints = [models.UniqueConstraint(
            fields=['product_key', 'manufacturer_key', 'package_key'], name='uniq_product_identity')]

    def __str__(self):
        return self.product_name


class RecallNotice(models.Model):
    """One recall notice (document); `recall_id` identifies it in the source data."""
    recall_id = _code(255, unique=True)
    document_number = _text()
    issuing_authority = _text()
    notice_date = _code(64)
    recall_type = _code(128)
    source_url = _text()

    class Meta:
        verbose_name = 'văn bản thu hồi'
        verbose_name_plural = 'văn bản thu hồi'

    def __str__(self):
        return self.document_number or self.recall_id


class RecallRecord(models.Model):
    """One processed CSV row. All 62 CSV columns are stored verbatim as text."""

    GROUP_CLEAN, GROUP_REVIEW, GROUP_SUPPLEMENT = 'clean', 'review', 'supplement'
    GROUPS = [(GROUP_CLEAN, 'clean'), (GROUP_REVIEW, 'review'), (GROUP_SUPPLEMENT, 'supplement')]
    REVIEW_NOT_REQUIRED, REVIEW_NEEDED, REVIEW_APPROVED, REVIEW_REJECTED = (
        'not_required', 'needs_review', 'approved', 'rejected')
    REVIEW_STATUSES = [
        (REVIEW_NOT_REQUIRED, 'Không cần duyệt'),
        (REVIEW_NEEDED, 'Cần duyệt'),
        (REVIEW_APPROVED, 'Đã duyệt'),
        (REVIEW_REJECTED, 'Từ chối'),
    ]

    # --- administrative state (not part of the CSV contract) ---
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='records')
    notice = models.ForeignKey(RecallNotice, on_delete=models.PROTECT, related_name='records')
    source_group = models.CharField(max_length=16, choices=GROUPS)
    review_status = models.CharField(max_length=16, choices=REVIEW_STATUSES, default=REVIEW_NOT_REQUIRED)
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1, help_text='Tăng mỗi lần dữ liệu đối sánh của dòng đổi.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # --- the 62 CSV columns, same names and order as data/processed/*.csv ---
    record_id = _code(64, unique=True)
    recall_id = _code(255)
    product_name = _text()
    product_category = _text()
    brand = _text()
    package_size = _text()
    batch_number = _code(128, db_index=True)
    manufacture_date = _code(64)
    expiry_date = _code(64)
    date_label = _text()
    manufacturer = _text()
    responsible_company = _text()
    declaration_number = _text()
    declaration_date_raw = _text()
    barcode = _text()
    recall_scope = _code(32)
    market = _code(32)
    geographic_scope = _text()
    notice_date = _code(64)
    notice_month = _code(32)
    document_number = _text()
    issuing_authority = _text()
    recall_type = _code(128)
    recall_reason = _text()
    recall_start_date = _code(64)
    recall_end_date = _code(64)
    status_as_of_snapshot = _code(128)
    source_url = _text()
    secondary_source_url = _text()
    source_locator = _text()
    verification_note = _text()
    matching_eligible = _code(16)
    retrieved_at = _code(64)
    source_file = _text()
    source_row = _code(64)
    source_description_raw = _text()
    manufacture_date_raw = _text()
    expiry_date_raw = _text()
    quality_flag = _code(255)
    source_table = _code(32)
    product_key = _code(500, db_index=True)
    batch_key = _code(128, db_index=True)
    batch_candidate_key = _code(128)
    manufacturer_key = _code(500)
    package_key = _code(255)
    manufacture_date_norm = _code(16)
    manufacture_date_state = _code(32)
    expiry_date_norm = _code(16)
    expiry_date_state = _code(32)
    notice_date_norm = _code(16)
    notice_date_state = _code(32)
    notice_month_norm = _code(16)
    batch_length = _code(16)
    batch_pattern = _code(64)
    leading_zero = _code(16)
    date_order_issue = _code(64)
    mfg_after_notice = _code(16)
    source_eligible = _code(16)
    duplicate_candidate = _code(16)
    same_product_batch_multiple_rows = _code(16)
    preprocessing_review_reason = _text()
    matching_eligible_clean = _code(16)

    class Meta:
        verbose_name = 'hồ sơ thu hồi'
        verbose_name_plural = 'hồ sơ thu hồi'
        ordering = ['record_id']
        indexes = [models.Index(fields=['source_group', 'is_active'])]
        permissions = [
            ('approve_recallrecord', 'Có thể duyệt hồ sơ review đưa vào clean'),
        ]

    def __str__(self):
        return f'{self.record_id} · {self.product_name}'


class ImportRun(models.Model):
    """One `import_recalls` execution (not written for --dry-run)."""
    STATUS_SUCCESS, STATUS_FAILED = 'success', 'failed'
    STATUSES = [(STATUS_SUCCESS, 'Thành công'), (STATUS_FAILED, 'Thất bại, đã rollback')]

    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(auto_now_add=True)
    data_dir = models.TextField()
    status = models.CharField(max_length=16, choices=STATUSES)
    counts = models.JSONField(default=dict, help_text='Theo nhóm: read, valid, duplicate, lỗi...; tổng created/updated/unchanged.')
    errors = models.JSONField(default=list, help_text='Danh sách lỗi mềm (dòng bị bỏ qua) hoặc lỗi nghiêm trọng.')
    version_before = models.PositiveIntegerField(default=0)
    version_after = models.PositiveIntegerField(default=0)
    backup_path = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'lần import'
        verbose_name_plural = 'lần import'
        ordering = ['-finished_at']
        permissions = [
            ('import_via_web', 'Có thể nhập CSV qua giao diện Admin'),
        ]

    def __str__(self):
        return f'Import {self.finished_at:%Y-%m-%d %H:%M} ({self.status})'


class DatasetState(models.Model):
    """Single row (pk=1): snapshot label and integer dataset version (R6)."""
    SINGLETON_PK = 1
    snapshot_label = _code(64)
    version = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'trạng thái dữ liệu'
        verbose_name_plural = 'trạng thái dữ liệu'

    def __str__(self):
        return f'{self.snapshot_label}#{self.version}'

    @classmethod
    def current(cls):
        """Read-only: the state row, or None before the first import."""
        return cls.objects.filter(pk=cls.SINGLETON_PK).first()

    @classmethod
    def bump(cls, snapshot_label=None):
        """Increase version by exactly 1. Must run inside the transaction that changed the data."""
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError('DatasetState.bump() phải chạy trong transaction.atomic().')
        state, _ = cls.objects.select_for_update().get_or_create(pk=cls.SINGLETON_PK)
        state.version += 1
        if snapshot_label:
            state.snapshot_label = snapshot_label
        state.save()
        return state


class AuditEntry(models.Model):
    """Append-only audit trail of data changes (ADM-19).

    `before`/`after` hold only the fields that changed (full snapshot for create/delete).
    Entries are never edited or deleted through the app; see docs/ADMIN_GUIDE.md for
    retention and rollback.
    """
    CREATE, UPDATE, DELETE = 'create', 'update', 'delete'
    ACTIVATE, DEACTIVATE, APPROVE = 'activate', 'deactivate', 'approve'
    SYNC, IMPORT, RESTORE = 'sync', 'import', 'restore'
    ACTIONS = [
        (CREATE, 'Tạo mới'),
        (UPDATE, 'Sửa'),
        (DELETE, 'Xóa'),
        (ACTIVATE, 'Kích hoạt'),
        (DEACTIVATE, 'Vô hiệu hóa'),
        (APPROVE, 'Duyệt vào clean'),
        (SYNC, 'Đồng bộ từ sản phẩm/văn bản'),
        (IMPORT, 'Nhập CSV'),
        (RESTORE, 'Khôi phục CSDL'),
    ]

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.SET_NULL, related_name='+')
    actor_username = models.CharField(max_length=150, blank=True, default='',
                                      help_text='Giữ lại tên người thao tác kể cả khi tài khoản bị xóa.')
    action = models.CharField(max_length=16, choices=ACTIONS)
    model_name = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64, blank=True, default='')
    record_id = models.CharField(max_length=64, blank=True, default='', db_index=True,
                                 help_text='record_id nguồn khi đối tượng là hồ sơ thu hồi.')
    object_repr = models.CharField(max_length=255, blank=True, default='')
    reason = models.TextField(blank=True, default='')
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    dataset_version = models.PositiveIntegerField(null=True, blank=True,
                                                  help_text='DatasetState.version ngay sau thao tác.')

    class Meta:
        verbose_name = 'nhật ký thay đổi'
        verbose_name_plural = 'nhật ký thay đổi'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.created_at:%Y-%m-%d %H:%M} {self.actor_username or "hệ thống"} {self.action} {self.object_repr}'
