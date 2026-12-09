"""The 62 processed CSV columns (contract v0.2 section 5.2), in CSV order.

`RecallRecord` stores every column as a text field with the same name, so the
DB adapter returns the exact CSV dict without any conversion (R3).
"""

CSV_COLUMNS = (
    'record_id', 'recall_id', 'product_name', 'product_category', 'brand', 'package_size',
    'batch_number', 'manufacture_date', 'expiry_date', 'date_label', 'manufacturer',
    'responsible_company', 'declaration_number', 'declaration_date_raw', 'barcode',
    'recall_scope', 'market', 'geographic_scope', 'notice_date', 'notice_month',
    'document_number', 'issuing_authority', 'recall_type', 'recall_reason',
    'recall_start_date', 'recall_end_date', 'status_as_of_snapshot', 'source_url',
    'secondary_source_url', 'source_locator', 'verification_note', 'matching_eligible',
    'retrieved_at', 'source_file', 'source_row', 'source_description_raw',
    'manufacture_date_raw', 'expiry_date_raw', 'quality_flag', 'source_table',
    'product_key', 'batch_key', 'batch_candidate_key', 'manufacturer_key', 'package_key',
    'manufacture_date_norm', 'manufacture_date_state', 'expiry_date_norm', 'expiry_date_state',
    'notice_date_norm', 'notice_date_state', 'notice_month_norm', 'batch_length',
    'batch_pattern', 'leading_zero', 'date_order_issue', 'mfg_after_notice', 'source_eligible',
    'duplicate_candidate', 'same_product_batch_multiple_rows', 'preprocessing_review_reason',
    'matching_eligible_clean',
)
assert len(CSV_COLUMNS) == 62 and len(set(CSV_COLUMNS)) == 62

GROUP_FILES = (
    ('clean', 'recall_batch_clean.csv'),
    ('review', 'recall_batch_review.csv'),
    ('supplement', 'recall_supplement.csv'),
)

VALID_SCOPES = ('SPECIFIC_BATCH', 'ALL_BATCHES', 'CONDITIONAL')
