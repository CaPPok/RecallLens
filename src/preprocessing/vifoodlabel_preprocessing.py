"""Đọc ZIP/thư mục gốc, kiểm tra ảnh và nhãn; không chạy OCR, không tạo ground truth mã lô."""
from pathlib import Path, PurePosixPath
from datetime import date
import json,re,zipfile,io,hashlib
from collections import Counter
import numpy as np
import pandas as pd
from PIL import Image, ImageOps
import cv2
from src.utils.data_utils import *

FIELDS=['product_name','ingredient','additive','warning','nutrition','origin','net_weight','mfg_date','expiry_date']

def has_value(v):
    if v is None:return False
    if isinstance(v,(list,dict)):return bool(v)
    return bool(text(v))

def classify_date(value):
    """Chỉ chuẩn hóa ngày có 3 thành phần tách rõ. Mã liền/không rõ -> REVIEW.
    Năm 2 chữ số: 20xx, giả định phạm vi bộ ảnh hiện đại, ghi quy tắc.
    Không lấy thông tin từ ngày khác hay từ kho thu hồi.
    """
    s=text(value)
    if not s:return '', 'MISSING', ''
    lo=s.casefold()
    if re.search(r'\b(xem|printed|see)\b|\b(?:in|ghi)\s+(?:trên|ở|tại|dưới)|\b(?:trên|dưới)\s+(?:bao bì|hộp|nhãn|nắp|đáy|thân)|dd\s*[/.-]\s*mm|ngày\s*[/.-]\s*tháng\s*[/.-]\s*năm',lo):
        return '', 'REFERENCE_ONLY', ''
    if re.search(r'\b(?:tháng|ngày|năm|tuần|months?|days?|years?)\b',lo) and re.search(r'\b(?:trước|kể từ|sau|tính từ|đối với|from|after|before)\b|\d+\s*(?:tháng|ngày|năm|tuần|months?|days?|years?)\b',lo):
        return '', 'RELATIVE_DURATION', ''
    # Ưu tiên yyyy-mm-dd; không cắt một phần ngày dài hoặc mã liền.
    ymd=r'(?<!\d)(\d{4})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{1,2})(?!\d)'
    dmy=r'(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4}|\d{2})(?!\d)'
    space=r'(?<!\d)(\d{1,2})\s+(\d{1,2})\s+(\d{4}|\d{2})(?!\d)'
    matches=list(re.finditer(ymd,s));fmt='YMD_SEPARATED'
    if matches: parts=[(int(a.group(1)),int(a.group(2)),int(a.group(3)),len(a.group(1))) for a in matches]
    else:
        matches=list(re.finditer(dmy,s));fmt='DMY_SEPARATED'
        if not matches:matches=list(re.finditer(space,s));fmt='DMY_SPACE'
        parts=[(int(a.group(3)),int(a.group(2)),int(a.group(1)),len(a.group(3))) for a in matches]
    if len(parts)!=1:return '', 'REVIEW_UNPARSED', ''
    y,m,d,n=parts[0]
    if n==2:y+=2000;fmt+='_YY'
    try:
        if not 1900<=y<=2100:raise ValueError('year')
        return date(y,m,d).isoformat(),'AVAILABLE',fmt
    except ValueError:return '', 'INVALID_DATE', fmt

def find_archive(root):
    ext=Path(root)/'data/external'
    files=sorted(ext.glob('*.zip'))
    hits=[p for p in files if 'vifood' in p.name.lower()]
    if len(hits)==1:return hits[0]
    if len(hits)>1:raise ValueError('Có nhiều ZIP ViFoodLabel; chỉ giữ một file hoặc truyền đường dẫn.')
    folders=[p for p in ext.iterdir() if p.is_dir() and 'vifood' in p.name.lower()]
    if len(folders)==1:return folders[0]
    raise FileNotFoundError('Đặt ViFoodLabel V2 ZIP hoặc thư mục giải nén trong data/external/.')

def inspect_image(blob):
    """Độ mờ Laplacian, độ sáng, tương phản trên ảnh grayscale resize cạnh dài <= 1024.
    Chỉ là chỉ số proxy; không gán ảnh mờ/in chìm từ các chỉ số này.
    """
    with Image.open(io.BytesIO(blob)) as im:
        im=ImageOps.exif_transpose(im).convert('RGB');w,h=im.size
        im.thumbnail((1024,1024),Image.Resampling.LANCZOS)
        gray=cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2GRAY)
        return dict(width=w,height=h,megapixels=round(w*h/1e6,4),aspect_ratio=round(w/h,4),orientation='portrait' if h>w else 'landscape' if w>h else 'square',gray_mean=round(float(gray.mean()),4),gray_std=round(float(gray.std()),4),laplacian_var=round(float(cv2.Laplacian(gray,cv2.CV_64F).var()),4),dark_fraction=round(float((gray<=15).mean()),6),bright_fraction=round(float((gray>=240).mean()),6),image_sha256=hashlib.sha256(blob).hexdigest())

def index_members(names):
    images={};labels={}
    for n in sorted(names):
        p=PurePosixPath(n);suffix=p.suffix.lower()
        if suffix not in {'.jpg','.jpeg','.png','.json'}:continue
        target=labels if suffix=='.json' else images
        if p.stem in target:raise ValueError(f'Trùng stem: {p.stem}')
        target[p.stem]=n
    return images,labels

def process_members(names,reader):
    images,labels=index_members(names);rows=[]
    for sid in sorted(set(images)|set(labels)):
        r={'sample_id':sid,'image_member':images.get(sid,''),'label_member':labels.get(sid,''),'pair_status':'PAIRED' if sid in images and sid in labels else 'IMAGE_ONLY' if sid in images else 'LABEL_ONLY','label_status':'MISSING','image_status':'MISSING','batch_number_gt':'','batch_annotation_status':'NOT_ANNOTATED','batch_visibility':'NOT_ASSESSED','recall_ground_truth':'UNKNOWN','image_quality_manual':'NOT_ASSESSED'}
        j={}
        if sid in labels:
            try:
                j=json.loads(reader(labels[sid]).decode('utf-8-sig'))
                if not isinstance(j,dict):raise ValueError('JSON not object')
                r['label_status']='OK';r['missing_schema_keys']='|'.join(k for k in FIELDS if k not in j);r['extra_schema_keys']='|'.join(sorted(set(j)-set(FIELDS)))
            except (ValueError,UnicodeError) as ex:r['label_status']='ERROR';r['label_error']=str(ex);j={}
        for k in FIELDS:r[k+'_present']=has_value(j.get(k))
        for k in ['product_name','origin','net_weight','mfg_date','expiry_date']:r[k+'_raw']=text(j.get(k))
        r['product_key']=name_key(j.get('product_name'))
        for k in ['ingredient','additive','warning','nutrition']:r[k+'_count']=len(j[k]) if isinstance(j.get(k),list) else 0
        for k in ['mfg_date','expiry_date']:
            r[k+'_norm'],r[k+'_state'],r[k+'_format']=classify_date(j.get(k))
        m,e=r['mfg_date_norm'],r['expiry_date_norm'];r['date_order_issue']='MFG_AFTER_EXPIRY' if m and e and m>e else 'MFG_EQUALS_EXPIRY' if m and e and m==e else ''
        if sid in images:
            try:r.update(inspect_image(reader(images[sid])));r['image_status']='OK'
            except Exception as ex:r['image_status']='ERROR';r['image_error']=str(ex)
        r['eligible_name_label']=bool(r['pair_status']=='PAIRED' and r['image_status']=='OK' and r['label_status']=='OK' and r['product_key'])
        rows.append(r)
    df=pd.DataFrame(rows)
    if df.empty:raise ValueError('Không tìm thấy dữ liệu ảnh/JSON.')
    df['duplicate_image_candidate']=df.image_sha256.fillna('').ne('')&df.image_sha256.duplicated(keep=False) if 'image_sha256' in df else False
    return df

def run(root,source=None):
    root=Path(root);source=Path(source) if source else find_archive(root)
    if source.is_file():
        with zipfile.ZipFile(source) as z:df=process_members(z.namelist(),z.read)
    else:df=process_members([p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()],lambda n:(source/n).read_bytes())
    write_csv(df,root/'data/processed/vifoodlabel_manifest.csv')
    # Mẫu bổ sung nhãn thủ công nếu có nhu cầu; không suy ra số lô từ nhãn ngày.
    audit=df[['sample_id','image_member','batch_number_gt','batch_visibility','image_quality_manual','recall_ground_truth']].copy()
    audit['reviewer']='';audit['evidence_note']=''
    target=root/'data/benchmark/vifoodlabel_audit_template.csv'
    if not target.exists():write_csv(audit,target)
    return df
