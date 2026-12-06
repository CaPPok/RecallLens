"""Quy tắc dùng chung. Không suy diễn mã lô hoặc ngày bị thiếu."""
from pathlib import Path
from datetime import date, datetime
import re
import unicodedata
import pandas as pd

SNAPSHOT = '2026-12-06'

def project_root(start=None):
    p = Path(start or Path.cwd()).resolve()
    for root in (p, *p.parents):
        if (root/'data'/'raw').is_dir() and (root/'src').is_dir():
            return root
    raise FileNotFoundError('Hãy chạy từ thư mục RecallLens hoặc notebooks/.')

def text(value):
    if value is None or (isinstance(value,float) and pd.isna(value)):
        return ''
    return unicodedata.normalize('NFC', str(value)).strip()

def name_key(value):
    # Giữ dấu tiếng Việt, dấu câu, quy cách; không gộp alias tự động.
    return ' '.join(text(value).split()).casefold()

def batch_key(value):
    # Bảo toàn số 0 đầu, dấu và chữ hoa/thường; chỉ trim ngoài + NFC.
    return text(value)

def iso_date(value):
    v=text(value)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',v): return ''
    try: return date.fromisoformat(v).isoformat()
    except ValueError: return ''

def read_csv(path):
    return pd.read_csv(path,dtype=str,keep_default_na=False,encoding='utf-8-sig')

def write_csv(df,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(path,index=False,encoding='utf-8-sig')

def true(value): return text(value).lower()=='true'

def edit_distance(a,b):
    """Levenshtein; chỉ để khảo sát ứng viên gần, không quyết định trùng."""
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        cur=[i]
        for j,y in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
        prev=cur
    return prev[-1]
