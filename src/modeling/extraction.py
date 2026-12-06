"""Independent rule-based extraction from OCR lines; no lookup-derived field values."""
import re
from src.utils.data_utils import name_key, text
from src.preprocessing.vifoodlabel_preprocessing import classify_date

LOT=r'(?:số\s*lô(?:\s*sản\s*xuất)?|mã\s*lô|lot(?:\s*(?:no\.?|number))?|batch(?:\s*(?:no\.?|number))?|production\s*code)'
PATTERNS={'batch_number':LOT,'manufacture_date':r'(?:nsx|ngày\s*sản\s*xuất|mfg(?:\s*date)?|mfd|manufacturing\s*date)','expiry_date':r'(?:hsd|hạn\s*sử\s*dụng|exp(?:iry|iration)?(?:\s*date)?|best\s*before|use\s*by)','product_name':r'(?:tên\s*(?:sản\s*phẩm|thực\s*phẩm)|product\s*name)','package_size':r'(?:khối\s*lượng\s*tịnh|net\s*weight|net\s*wt)','manufacturer':r'(?:nhà\s*sản\s*xuất|sản\s*xuất\s*bởi|manufactured\s*by)'}
ALL='|'.join('(?:'+p+')' for p in PATTERNS.values())
MARK=re.compile(r'(?<!\w)(?P<label>'+ALL+r')(?!\w)\s*[:：#\-]?\s*',re.I)

def extract(lines):
    lines=[{'text':text(x)} if isinstance(x,str) else x for x in lines]
    found={k:[] for k in PATTERNS}
    for i,line in enumerate(lines):
        s=text(line.get('text')); marks=list(MARK.finditer(s))
        for j,m in enumerate(marks):
            key=next(k for k,p in PATTERNS.items() if re.fullmatch(p,m['label'],re.I))
            value=s[m.end():marks[j+1].start() if j+1<len(marks) else len(s)].strip(' :;')
            # Avoid guessing values from arbitrary following lines (OCR ordering not guaranteed).
            if value: found[key].append((value,line.get('confidence'),i))
    out={}
    for k,items in found.items():
        vals={};raw=[];states=[]
        for v,conf,i in items:
            raw.append(v)
            if k in ('manufacture_date','expiry_date'):
                norm,state,_=classify_date(v)
            elif k=='batch_number':
                norm=v if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9./_-]{1,39}',v) and re.search(r'\d',v) else ''
                state='AVAILABLE' if norm else 'REVIEW_UNPARSED'
            else: norm=v;state='AVAILABLE'
            states.append(state)
            if norm: vals[norm]={'value':norm,'confidence':conf,'line_index':i}
        valid=list(vals.values())
        state='AVAILABLE' if len(valid)==1 and all(s=='AVAILABLE' for s in states) else 'AMBIGUOUS' if len(valid)>1 or (valid and len(set(states))>1) else states[0] if states else 'MISSING'
        out[k]={'value':valid[0]['value'] if state=='AVAILABLE' else '', 'state':state,'raw':raw,'candidates':valid,'source':'OCR'}
    # Unlabelled product name is a suggestion only, not an extracted fact.
    if not out['product_name']['value']:
        def rank(line):
            poly=line.get('polygon') or []
            try: height=max(p[1] for p in poly)-min(p[1] for p in poly)
            except (ValueError,TypeError,IndexError):height=0
            return (height,float(line.get('confidence') or 0))
        skip=re.compile(r'(?:thành phần|ingredients|dinh dưỡng|nutrition|bảo quản|storage|hướng dẫn|warning|www\.|https?://|địa chỉ|điện thoại|sản xuất tại)',re.I)
        candidates=[l for l in lines if 4<=len(text(l.get('text')))<=90 and not MARK.search(text(l.get('text'))) and not skip.search(text(l.get('text'))) and re.search(r'[A-Za-zÀ-ỹ]',text(l.get('text')))]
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
