"""Independent rule-based extraction from OCR lines; no lookup-derived field values."""
import re
import unicodedata
from src.utils.data_utils import name_key, text
from src.preprocessing.vifoodlabel_preprocessing import classify_date
from src.modeling.dates import parse_full_date

LOT=r'(?:số\s*lô(?:\s*sản\s*xuất)?|mã\s*lô|lot(?:\s*(?:no\.?|number))?|batch(?:\s*(?:no\.?|number))?|production\s*code)'
PATTERNS={'batch_number':LOT,'manufacture_date':r'(?:nsx|ngày\s*sản\s*xuất|mfg(?:\s*date)?|mfd|manufacturing\s*date)','expiry_date':r'(?:hsd|hạn\s*sử\s*dụng|exp(?:iry|iration)?(?:\s*date)?|best\s*before|use\s*by)','product_name':r'(?:tên\s*(?:sản\s*phẩm|thực\s*phẩm)|product\s*name)','package_size':r'(?:khối\s*lượng\s*tịnh|net\s*weight|net\s*wt)','manufacturer':r'(?:nhà\s*sản\s*xuất|sản\s*xuất\s*bởi|manufactured\s*by)'}
ALL='|'.join('(?:'+p+')' for p in PATTERNS.values())
MARK=re.compile(r'(?<!\w)(?P<label>'+ALL+r')(?!\w)\s*[:：#\-]?\s*',re.I)

def extract(lines,name_filter=None):
    # name_filter (app path only, T2.06): extra test for unlabelled product-name suggestions; None keeps DSC behaviour.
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
        candidates=[l for l in lines if 4<=len(text(l.get('text')))<=90 and not MARK.search(text(l.get('text'))) and not skip.search(text(l.get('text'))) and re.search(r'[A-Za-zÀ-ỹ]',text(l.get('text'))) and (name_filter is None or name_filter(text(l.get('text'))))]
        suggestions=list(dict.fromkeys(text(l.get('text')) for l in sorted(candidates,key=rank,reverse=True)))[:5]
        out['product_name']['suggestions']=suggestions
        # Unlabelled OCR line remains a suggested field; user must confirm.
        if suggestions and out['product_name']['state']=='MISSING':out['product_name']['state']='SUGGESTED'
    if out['manufacture_date']['value'] and out['expiry_date']['value'] and out['manufacture_date']['value']>out['expiry_date']['value']:
        for k in ('manufacture_date','expiry_date'):out[k]['state']='INVALID_DATE';out[k]['value']=''
    return out

# --- App path only (T2.06, KI-04). `extract` above is unchanged so DSC results stay reproducible.
# The Latin OCR model drops or swaps Vietnamese diacritics on labels ("Số lô" -> "Só lô", "So lo").
# Labels are matched ignoring diacritics only (words separated by whitespace, so 'Solo' is not 'Số lô'): no fuzzy matching, no O/0 or I/1 swaps, values untouched.
FOLDED_LABELS = (
    (r'so\s+lo(?:\s+san\s+xuat)?|ma\s+lo', 'Số lô'),
    (r'ngay\s+san\s+xuat', 'Ngày sản xuất'),
    (r'han\s+su\s+dung', 'Hạn sử dụng'),
    (r'ten\s+(?:san\s+pham|thuc\s+pham)', 'Tên sản phẩm'),
    (r'khoi\s+luong\s+tinh', 'Khối lượng tịnh'),
    (r'nha\s+san\s+xuat|san\s+xuat\s+boi', 'Nhà sản xuất'),
)
FOLD_MARK = re.compile(r'(?<!\w)(?:' + '|'.join(f'(?P<l{i}>{p})' for i, (p, _) in enumerate(FOLDED_LABELS))
                       + r')(?!\w)', re.I)


def _fold_char(c):
    if c in 'đĐ':
        return 'd' if c == 'đ' else 'D'
    return unicodedata.normalize('NFD', c)[0]


def fold_diacritics(s):
    """Remove Vietnamese diacritics one character at a time, so indices match the input string."""
    return ''.join(_fold_char(c) for c in s)


def restore_label_marks(lines):
    """OCR lines (dict or str) -> new list of dicts whose diacritic-damaged field labels are rewritten
    to the canonical Vietnamese label. Text outside the label span (the value) is copied unchanged."""
    out = []
    for x in lines:
        line = {'text': text(x)} if isinstance(x, str) else dict(x)
        s = text(line.get('text'))
        folded = fold_diacritics(s)
        parts, pos = [], 0
        for m in FOLD_MARK.finditer(folded):
            canonical = FOLDED_LABELS[int(m.lastgroup[1:])][1]
            parts += [s[pos:m.start()], canonical]
            pos = m.end()
        if parts:
            line['text'] = ''.join(parts) + s[pos:]
        out.append(line)
    return out


# Label alone on its line (vertical or split print, KI-10): the value may sit on the next line, but OCR
# line order is not guaranteed, so that line is offered as a candidate only and never fills `value`.
ADJACENT_KEYS = ('batch_number', 'manufacture_date', 'expiry_date')


def name_like(s):
    """A product-name suggestion needs >= 3 letters and no more digits than letters (drops dates, times, symbols)."""
    letters = len(re.findall(r'[A-Za-zÀ-ỹ]', s))
    return letters >= 3 and letters >= len(re.findall(r'\d', s))


def _adjacent_value(key, s):
    """Normalised value if `s` alone is a valid value for `key`, else ''. Lots: same rule as `extract`.
    Dates: `dates.parse_full_date` (v0.5: also "09 06.2027", "020426"; only full dates)."""
    if key == 'batch_number':
        return s if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9./_-]{1,39}', s) and re.search(r'\d', s) else ''
    return parse_full_date(s)


def add_adjacent_candidates(lines, fields):
    """In place: a batch/date label with no value on its line -> REVIEW_UNPARSED, next line as candidate.
    Only when `extract` found no value at all for that field (empty `raw`)."""
    for i, line in enumerate(lines):
        s = text(line.get('text'))
        marks = list(MARK.finditer(s))
        if not marks or s[marks[-1].end():].strip(' :;'):
            continue
        key = next(k for k, p in PATTERNS.items() if re.fullmatch(p, marks[-1]['label'], re.I))
        f = fields[key]
        if key not in ADJACENT_KEYS or f['raw']:
            continue
        f['state'], f['value'] = 'REVIEW_UNPARSED', ''
        nxt = lines[i + 1] if i + 1 < len(lines) else {}
        nv = text(nxt.get('text'))
        norm = _adjacent_value(key, nv) if nv and not MARK.search(nv) else ''
        if norm and all(c['value'] != norm for c in f['candidates']):
            f['candidates'].append({'value': norm, 'confidence': nxt.get('confidence'), 'line_index': i + 1})
    return fields


# Field with no label anywhere (state MISSING, contract v0.4): a line shaped like a full date, or a token shaped like
# a lot code, is offered as a candidate only (state REVIEW_UNPARSED). Nothing fills `value`; the user picks and
# confirms. Pattern rules, not a trained model; independent of the recall data (no lookup).
# 6-20 letters/digits with >= 1 letter and >= 3 digits ("51700017C2"). Digit-only lots are not offered: without a
# label they cannot be told apart from dates, barcodes or phone numbers.
UNLABELED_LOT = re.compile(r'(?<![\w./-])(?=[A-Za-z0-9]*[A-Za-z])(?=(?:[A-Za-z]*\d){3})[A-Za-z0-9]{6,20}(?![\w./-])')
UNIT_SUFFIX = re.compile(r'\d(?:g|kg|mg|mcg|ml|l|iu|kcal|cal)$', re.I)
CERT_PREFIX = re.compile(r'(?:iso|haccp|tcvn|qcvn|fssc|gmp|brc)', re.I)  # "ISO22000" is a standard, not a lot
MAX_UNLABELED = 5


def add_unlabeled_candidates(lines, fields):
    """In place: batch/date fields still MISSING get candidates from unlabelled lines, state REVIEW_UNPARSED.
    Dates: the full date of each line (`dates.parse_full_date`; NSX listed oldest first, HSD newest first), minus dates
    already offered for the other date field before this step. Lots: `UNLABELED_LOT` tokens, not a unit ("800g")
    or a standard ("ISO22000")."""
    dates, lots = [], []
    for i, line in enumerate(lines):
        s = text(line.get('text'))
        if MARK.search(s):
            continue
        iso = parse_full_date(s)
        if iso:
            dates.append((iso, line.get('confidence'), i))
        lots += [(m.group(), line.get('confidence'), i) for m in UNLABELED_LOT.finditer(s)
                 if not UNIT_SUFFIX.search(m.group()) and not CERT_PREFIX.match(m.group())]

    def taken(key):
        f = fields[key]
        return {f['value']} | {c['value'] for c in f['candidates']}

    def offer(key, items, exclude=()):
        f = fields[key]
        if f['state'] != 'MISSING' or f['raw']:
            return
        for value, conf, i in items:
            if value in exclude or any(c['value'] == value for c in f['candidates']):
                continue
            f['candidates'].append({'value': value, 'confidence': conf, 'line_index': i, 'basis': 'UNLABELED'})
            if len(f['candidates']) >= MAX_UNLABELED:
                break
        if f['candidates']:
            f['state'] = 'REVIEW_UNPARSED'

    before = {k: taken(k) for k in ('manufacture_date', 'expiry_date')}
    offer('manufacture_date', sorted(dates, key=lambda x: (x[0], x[2])), before['expiry_date'])
    offer('expiry_date', sorted(dates, key=lambda x: (x[0], -x[2]), reverse=True), before['manufacture_date'])
    offer('batch_number', lots)
    return fields


def add_reparsed_date_candidates(lines, fields):
    """In place (v0.5): a labelled NSX/HSD whose value `classify_date` could not read (REVIEW_UNPARSED, e.g.
    "HSD 221120", "NSX 02 04 26") gets the full date `dates.parse_full_date` finds in that value as a candidate.
    State stays REVIEW_UNPARSED: the user picks and confirms."""
    for key in ('manufacture_date', 'expiry_date'):
        f = fields[key]
        if f['state'] != 'REVIEW_UNPARSED':
            continue
        for raw in f['raw']:
            iso = parse_full_date(raw)
            if not iso or any(c['value'] == iso for c in f['candidates']):
                continue
            i = next((j for j, l in enumerate(lines) if raw and raw in text(l.get('text'))), None)
            f['candidates'].append({'value': iso, 'confidence': lines[i].get('confidence') if i is not None else None,
                                    'line_index': i, 'basis': 'LABEL_REPARSED'})
    return fields


def extract_app(lines):
    """Extraction used by the web app: `extract` on lines with restored labels (KI-04), name suggestions
    filtered by `name_like`, adjacent-line candidates (KI-10), unlabelled candidates (v0.4) and labelled dates
    re-read with `dates.parse_full_date` (v0.5). `extract` itself is unchanged for DSC."""
    restored = restore_label_marks(lines)
    fields = add_adjacent_candidates(restored, extract(restored, name_filter=name_like))
    fields = add_reparsed_date_candidates(restored, fields)
    return add_unlabeled_candidates(restored, fields)


def to_query(fields,corrections=None,scope_verified=False):
    """Corrections are user-supplied, never credited to OCR. Scope verified after reading notice."""
    corrections=corrections or {};q={'input_source':'OCR','market':'VN','scope_verified':bool(scope_verified)}
    for k,f in fields.items():q[k]=text(corrections[k]) if k in corrections else f['value'] if f['state']=='AVAILABLE' else ''
    q['suggested_product_names']=fields['product_name'].get('suggestions',[])
    q.update(product_state='AVAILABLE' if text(corrections.get('product_name')) else fields['product_name']['state'],batch_state='AVAILABLE' if text(corrections.get('batch_number')) else fields['batch_number']['state'],identity_verified=bool(text(corrections.get('product_name'))),batch_verified=bool(text(corrections.get('batch_number'))))
    return q
