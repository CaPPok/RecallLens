"""Independent rule-based extraction from OCR lines; no lookup-derived field values."""
import re
import unicodedata
from src.utils.data_utils import name_key, text
from src.preprocessing.vifoodlabel_preprocessing import classify_date

LOT=r'(?:số\s*lô(?:\s*sản\s*xuất)?|mã\s*lô|lot(?:\s*(?:no\.?|number))?|batch(?:\s*(?:no\.?|number))?|production\s*code)'
PATTERNS={'batch_number':LOT,'manufacture_date':r'(?:nsx|ngày\s*sản\s*xuất|mfg(?:\s*date)?|mfd|manufacturing\s*date)','expiry_date':r'(?:hsd|hạn\s*sử\s*dụng|exp(?:iry|iration)?(?:\s*date)?|best\s*before|use\s*by)','product_name':r'(?:tên\s*(?:sản\s*phẩm|thực\s*phẩm)|product\s*name)','package_size':r'(?:khối\s*lượng\s*tịnh|net\s*weight|net\s*wt)','manufacturer':r'(?:nhà\s*sản\s*xuất|sản\s*xuất\s*bởi|manufactured\s*by)'}

def fold(s):
    """Drop Vietnamese diacritics one char at a time (same length, so match offsets stay valid on the original).

    OCR often loses or swaps accents on labels ("Só lô", "So lo"; KI-09). Only labels are matched on the folded
    text; values are always cut from the original string."""
    return ''.join('d' if c=='đ' else 'D' if c=='Đ' else unicodedata.normalize('NFD',c)[0] for c in s)

PATTERNS={k:fold(p) for k,p in PATTERNS.items()}
ALL='|'.join('(?:'+p+')' for p in PATTERNS.values())
MARK=re.compile(r'(?<!\w)(?P<label>'+ALL+r')(?!\w)\s*[:：#\-]?\s*',re.I)
LOT_VALUE=re.compile(r'[A-Za-z0-9][A-Za-z0-9./_-]{1,39}')

def parse(key,v):
    """(normalized value or '', state) for one raw value of ``key``."""
    if key in ('manufacture_date','expiry_date'):
        norm,state,_=classify_date(v);return norm,state
    if key=='batch_number':
        norm=v if LOT_VALUE.fullmatch(v) and re.search(r'\d',v) else ''
        return norm,'AVAILABLE' if norm else 'REVIEW_UNPARSED'
    return v,'AVAILABLE'

def _box(line):
    try:
        poly=[(float(x),float(y)) for x,y in line.get('polygon') or []]
    except (TypeError,ValueError):return None
    if len(poly)<3:return None
    xs,ys=[p[0] for p in poly],[p[1] for p in poly]
    return min(xs),min(ys),max(xs),max(ys)

def rows(lines):
    """Group consecutive OCR boxes printed on the same row: same image, next box to the right, vertical overlap at
    least half the smaller box. RapidOCR often splits one printed line into boxes ("Só" | "lô:" | "51240017A1").
    Lines without a polygon stay alone. Returns lists of line indexes."""
    out=[]
    for i,line in enumerate(lines):
        b=_box(line)
        if out and b:
            prev=lines[out[-1][-1]];pb=_box(prev)
            if pb and prev.get('image_index',0)==line.get('image_index',0) and b[0]>=pb[0]:
                overlap=min(b[3],pb[3])-max(b[1],pb[1])
                if overlap>0 and overlap>=0.5*min(b[3]-b[1],pb[3]-pb[1]):
                    out[-1].append(i);continue
        out.append([i])
    return out

def row_text(lines,row):
    """Joined row text and, for each character, the index of the OCR line it comes from."""
    s='';owner=[]
    for n,i in enumerate(row):
        t=text(lines[i].get('text'))
        if n:s+=' ';owner.append(i)
        s+=t;owner+=[i]*len(t)
    return s,owner

def value_at(s,owner,start,end):
    """(value, line index, value cut at the end of its first OCR box or None) for s[start:end]."""
    chunk=s[start:end];lead=len(chunk)-len(chunk.lstrip(' :;'));value=chunk.strip(' :;')
    if not value:return '',None,None
    i=owner[start+lead];last=max(n for n in range(start+lead,end) if owner[n]==i)
    first=s[start+lead:last+1].strip(' :;')
    return value,i,first if first!=value else None

def parse_any(key,value,first):
    """parse() on the whole value; if invalid and the value spans boxes, on its first box only."""
    norm,state=parse(key,value)
    return parse(key,first) if not norm and first else (norm,state)

def next_row_candidate(key,lines,groups,r):
    """Label alone at the end of row ``r`` (vertical print, KI-10): the next row of the same image, if it has no
    label and parses as a valid value, becomes a candidate only. Never the field value: OCR order is not guaranteed."""
    if key not in ('batch_number','manufacture_date','expiry_date') or r+1>=len(groups):return None
    nxt=groups[r+1]
    if lines[nxt[0]].get('image_index',0)!=lines[groups[r][-1]].get('image_index',0):return None
    s,owner=row_text(lines,nxt)
    if not s.strip() or MARK.search(fold(s)):return None
    value,i,first=value_at(s,owner,0,len(s))
    norm,state=parse_any(key,value,first)
    return {'value':norm,'confidence':lines[i].get('confidence'),'line_index':i} if norm and state=='AVAILABLE' else None

def extract(lines):
    lines=[{'text':text(x)} if isinstance(x,str) else x for x in lines]
    found={k:[] for k in PATTERNS};label_only={k:[] for k in PATTERNS};label_lines=set()
    groups=rows(lines)
    for r,row in enumerate(groups):
        s,owner=row_text(lines,row);marks=list(MARK.finditer(fold(s)))
        if marks:label_lines.update(row)
        for j,m in enumerate(marks):
            key=next(k for k,p in PATTERNS.items() if re.fullmatch(p,m['label'],re.I))
            value,i,first=value_at(s,owner,m.end(),marks[j+1].start() if j+1<len(marks) else len(s))
            # Values only from the label's own row; a label alone gives at most a next-row candidate (below).
            if value:found[key].append((value,first,lines[i].get('confidence'),i))
            elif j+1==len(marks):label_only[key].append(next_row_candidate(key,lines,groups,r))
    out={}
    for k,items in found.items():
        vals={};raw=[];states=[]
        for v,first,conf,i in items:
            raw.append(v)
            norm,state=parse_any(k,v,first)
            states.append(state)
            if norm: vals[norm]={'value':norm,'confidence':conf,'line_index':i}
        valid=list(vals.values())
        state='AVAILABLE' if len(valid)==1 and all(s=='AVAILABLE' for s in states) else 'AMBIGUOUS' if len(valid)>1 or (valid and len(set(states))>1) else states[0] if states else 'MISSING'
        if state=='MISSING' and label_only[k]:
            # Label seen, value not on its line: REVIEW_UNPARSED, next-line values are candidates for the user only.
            state='REVIEW_UNPARSED';valid=list({c['value']:c for c in label_only[k] if c}.values())
        out[k]={'value':valid[0]['value'] if state=='AVAILABLE' else '', 'state':state,'raw':raw,'candidates':valid,'source':'OCR'}
    # Unlabelled product name is a suggestion only, not an extracted fact.
    if not out['product_name']['value']:
        def rank(line):
            poly=line.get('polygon') or []
            try: height=max(p[1] for p in poly)-min(p[1] for p in poly)
            except (ValueError,TypeError,IndexError):height=0
            return (height,float(line.get('confidence') or 0))
        skip=re.compile(r'(?:thành phần|ingredients|dinh dưỡng|nutrition|bảo quản|storage|hướng dẫn|warning|www\.|https?://|địa chỉ|điện thoại|sản xuất tại)',re.I)
        # Date-like lines ("27 10 26 B2 16:30", KI-10) and next-line value candidates are never name suggestions.
        used=label_lines|{c['line_index'] for k in ('batch_number','manufacture_date','expiry_date') for c in out[k]['candidates']}
        candidates=[l for n,l in enumerate(lines) if n not in used and 4<=len(text(l.get('text')))<=90 and not MARK.search(fold(text(l.get('text')))) and not skip.search(text(l.get('text'))) and re.search(r'[A-Za-zÀ-ỹ]',text(l.get('text'))) and classify_date(text(l.get('text')))[1]!='AVAILABLE']
        suggestions=list(dict.fromkeys(text(l.get('text')) for l in sorted(candidates,key=rank,reverse=True)))[:5]
        out['product_name']['suggestions']=suggestions
        # Unlabelled OCR line remains a suggested field; user must confirm.
        if suggestions and out['product_name']['state']=='MISSING':out['product_name']['state']='SUGGESTED'
    if out['manufacture_date']['value'] and out['expiry_date']['value'] and out['manufacture_date']['value']>out['expiry_date']['value']:
        for k in ('manufacture_date','expiry_date'):out[k]['state']='INVALID_DATE';out[k]['value']=''
    return out

def to_query(fields,corrections=None,scope_verified=False):
    """Corrections are user-supplied, never credited to OCR. Scope verified after reading notice."""
    corrections=corrections or {};q={'input_source':'OCR','market':'VN','scope_verified':bool(scope_verified)}
    for k,f in fields.items():q[k]=text(corrections[k]) if k in corrections else f['value'] if f['state']=='AVAILABLE' else ''
    q['suggested_product_names']=fields['product_name'].get('suggestions',[])
    q.update(product_state='AVAILABLE' if text(corrections.get('product_name')) else fields['product_name']['state'],batch_state='AVAILABLE' if text(corrections.get('batch_number')) else fields['batch_number']['state'],identity_verified=bool(text(corrections.get('product_name'))),batch_verified=bool(text(corrections.get('batch_number'))))
    return q
