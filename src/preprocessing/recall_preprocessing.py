"""Tiền xử lý snapshot thu hồi v0.4; giữ nguyên 39 trường nguồn."""
from pathlib import Path
import pandas as pd
from src.utils.data_utils import *

REQUIRED={'record_id','recall_id','product_name','batch_number','manufacture_date','expiry_date','notice_date','notice_month','recall_scope','market','source_url','source_locator','matching_eligible','quality_flag'}
FILES={'batch':'RecallGuard_VN_recalls_v04.csv','supplement':'RecallGuard_VN_bo_sung_v04.csv'}

def prepare_table(raw,kind):
    if REQUIRED-set(raw.columns):raise ValueError(f'Thiếu cột: {REQUIRED-set(raw.columns)}')
    if raw.record_id.eq('').any() or raw.record_id.duplicated().any():raise ValueError('record_id phải có và duy nhất')
    out=raw.copy()
    out['source_table']=kind
    out['product_key']=out.product_name.map(name_key)
    out['batch_key']=out.batch_number.map(batch_key)
    out['batch_candidate_key']=out.batch_key.str.upper() # chỉ để tìm ứng viên
    out['manufacturer_key']=out.manufacturer.map(name_key)
    out['package_key']=out.package_size.map(name_key)
    for c in ['manufacture_date','expiry_date','notice_date']:
        out[c+'_norm']=out[c].map(iso_date)
        out[c+'_state']=['AVAILABLE' if n else ('INVALID' if text(v) else 'MISSING') for v,n in zip(out[c],out[c+'_norm'])]
    out['notice_month_norm']=[n[:7] if n else (m if len(m)==7 and iso_date(m+'-01') else '') for n,m in zip(out.notice_date_norm,out.notice_month)]
    out['batch_length']=out.batch_key.str.len()
    out['batch_pattern']=out.batch_key.map(lambda s: 'MISSING' if not s else 'DIGITS' if s.isascii() and s.isdigit() else 'LETTERS' if s.isalpha() else 'ALPHANUMERIC' if s.isalnum() else 'WITH_SEPARATOR_OR_OTHER')
    out['leading_zero']=out.batch_key.str.startswith('0')
    out['date_order_issue']=[('MFG_AFTER_EXPIRY' if m>e else 'MFG_EQUALS_EXPIRY' if m==e else '') if m and e else '' for m,e in zip(out.manufacture_date_norm,out.expiry_date_norm)]
    out['mfg_after_notice']=[bool(m and n and m>n) for m,n in zip(out.manufacture_date_norm,out.notice_date_norm)]
    out['source_eligible']=out.matching_eligible.map(true)
    # Duplicate candidate: cùng hồ sơ, cùng định danh trích xuất; không tự xóa.
    dup_cols=['recall_id','product_key','batch_key','manufacture_date_norm','expiry_date_norm','package_key','manufacturer_key']
    out['duplicate_candidate']=out.duplicated(dup_cols,keep=False)&out.batch_key.ne('')
    out['same_product_batch_multiple_rows']=out.duplicated(['product_key','batch_key'],keep=False)&out.batch_key.ne('')
    checks=[]
    for r in out.itertuples():
        reasons=[]
        if not r.source_eligible:reasons.append('SOURCE_REVIEW_OR_NON_BATCH')
        if r.recall_scope!='SPECIFIC_BATCH':reasons.append('NON_BATCH_SCOPE')
        if not r.product_key:reasons.append('MISSING_PRODUCT')
        if not r.batch_key:reasons.append('MISSING_BATCH')
        if not r.source_url:reasons.append('MISSING_SOURCE')
        if r.market!='VN':reasons.append('MARKET_NOT_VN')
        if r.date_order_issue:reasons.append(r.date_order_issue)
        if r.mfg_after_notice:reasons.append('MFG_AFTER_NOTICE')
        if 'INVALID' in (r.manufacture_date_state,r.expiry_date_state,r.notice_date_state):reasons.append('INVALID_NORMALIZED_DATE')
        checks.append('|'.join(reasons))
    out['preprocessing_review_reason']=checks
    out['matching_eligible_clean']=out.preprocessing_review_reason.eq('')
    return out

def run(root):
    root=Path(root);dest=root/'data/processed';dest.mkdir(parents=True,exist_ok=True)
    data={k:prepare_table(read_csv(root/'data/raw'/f),k) for k,f in FILES.items()}
    main,supp=data['batch'],data['supplement']; allrows=pd.concat([main,supp],ignore_index=True)
    if allrows.record_id.duplicated().any():raise ValueError('ID trùng giữa hai bảng')
    clean=main[main.matching_eligible_clean].copy();review=main[~main.matching_eligible_clean].copy()
    for name,df in [('recall_batch_all',main),('recall_batch_clean',clean),('recall_batch_review',review),('recall_supplement',supp)]:write_csv(df,dest/(name+'.csv'))
    return main,clean,review,supp
