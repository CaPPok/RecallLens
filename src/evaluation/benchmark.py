"""Controlled text benchmark derived from a fixed snapshot, NOT independent real-world labels."""
import hashlib, string
from collections import defaultdict
from src.utils.data_utils import read_csv, write_csv, name_key, batch_key
import pandas as pd

def split_key(k):return 'development' if int(hashlib.sha256(('recalllens-v1:'+k).encode()).hexdigest()[:8],16)%5==0 else 'test'

def build(root):
    p=root/'data/processed';clean=read_csv(p/'recall_batch_clean.csv');all_=read_csv(p/'recall_batch_all.csv');supp=read_csv(p/'recall_supplement.csv')
    all_pairs=set(zip(all_.product_key,all_.batch_key)); by_name=defaultdict(set)
    for n,b in all_pairs:by_name[n].add(b)
    excluded=set(supp.product_key);rows=[]
    def add(r,scenario,label,obs_name,obs_batch,truth_batch):
        rows.append(dict(case_id=f'{r.record_id}:{scenario}',split=split_key(r.product_key),group=r.product_key,origin='CONTROLLED_TEXT',scenario=scenario,truth=label,source_record_id=r.record_id,product_name=obs_name,batch_number=obs_batch,truth_product_name=r.product_name,truth_batch_number=truth_batch,manufacturer=r.manufacturer,package_size=r.package_size,manufacture_date=r.manufacture_date_norm,expiry_date=r.expiry_date_norm,responsible_company=r.responsible_company,market='VN',scope_verified=True))
    for r in clean.itertuples(index=False):
        if r.product_key in excluded:continue
        b=r.batch_key;n=r.product_name
        # negatives absent from ALL known rows, including review. Not claims of food safety.
        near=next((b[:i]+c+b[i+1:] for i in range(len(b)-1,-1,-1) for c in string.digits+string.ascii_uppercase if c!=b[i] and b[:i]+c+b[i+1:] not in by_name[r.product_key]),None)
        far='SYNTH'+hashlib.sha256(r.record_id.encode()).hexdigest()[:10].upper()
        if far in by_name[r.product_key]:raise ValueError('negative collision')
        add(r,'positive_exact',1,n,b,b)
        if near:
            add(r,'positive_lot_typo',1,n,near,b)
            add(r,'negative_same_name_near_lot',0,n,near,near)
        # Explicit OCR confusables, still only simulated string edits.
        confusion={'0':'O','O':'0','1':'I','I':'1','5':'S','S':'5','8':'B','B':'8','2':'Z','Z':'2'}
        conf=next((b[:i]+confusion[c]+b[i+1:] for i,c in enumerate(b) if c in confusion and b[:i]+confusion[c]+b[i+1:] not in by_name[r.product_key] and b[:i]+confusion[c]+b[i+1:]!=near),None)
        if conf:
            add(r,'positive_ocr_confusable',1,n,conf,b)
            add(r,'negative_confusable_lot',0,n,conf,conf)
        add(r,'negative_same_name_far_lot',0,n,far,far)
        add(r,'positive_missing_lot',1,n,'',b)
        unknown='SYNTHETIC ITEM '+r.record_id
        if name_key(unknown) not in by_name:add(r,'negative_unknown_product',0,unknown,b,b)
        # Name typo only if it does not collide with another real name.
        typo=n[:-1] if len(n)>4 else n+'X'
        if name_key(typo) not in by_name and name_key(typo) not in excluded:add(r,'positive_name_typo',1,typo,b,b)
        # real batch string from a different product, assigned to this product in a controlled negative
        other=next((x for x in sorted(set(all_.batch_key)-by_name[r.product_key]) if x),None)
        if other:add(r,'negative_other_product_lot',0,n,other,other)
    df=pd.DataFrame(rows);write_csv(df,root/'data/benchmark/matching_controlled.csv');return df
