"""Independent rule-based extraction from OCR lines; no lookup-derived field values."""
import re
import unicodedata
from src.utils.data_utils import name_key, text
from src.preprocessing.vifoodlabel_preprocessing import classify_date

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
    """Normalised value if `s` alone is a valid value for `key` (same rules as `extract`), else ''."""
    if key == 'batch_number':
        return s if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9./_-]{1,39}', s) and re.search(r'\d', s) else ''
    norm, state, _ = classify_date(s)
    return norm if state == 'AVAILABLE' else ''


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


def _box(line):
    try:
        poly = [(float(x), float(y)) for x, y in line.get('polygon') or []]
    except (TypeError, ValueError):
        return None
    if len(poly) < 3:
        return None
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def join_rows(lines):
    """RapidOCR often splits one printed line into boxes ("Só" | "lô:" | "51240017A1", KI-09). Consecutive boxes of
    the same image, each to the right of the previous one and overlapping it vertically by at least half the
    smaller box, become one line (texts joined by a space). Lines without a polygon are never joined.
    Returns (joined lines as dicts, owners: for each joined line the indexes of its OCR lines)."""
    lines = [{'text': text(x)} if isinstance(x, str) else x for x in lines]
    owners = []
    for i, line in enumerate(lines):
        b = _box(line)
        if owners and b:
            prev = lines[owners[-1][-1]]
            pb = _box(prev)
            if pb and prev.get('image_index', 0) == line.get('image_index', 0) and b[0] >= pb[0]:
                overlap = min(b[3], pb[3]) - max(b[1], pb[1])
                if overlap > 0 and overlap >= 0.5 * min(b[3] - b[1], pb[3] - pb[1]):
                    owners[-1].append(i)
                    continue
        owners.append([i])
    joined = []
    for row in owners:
        first = lines[row[0]]
        if len(row) == 1:
            joined.append(first)
            continue
        boxes = [_box(lines[i]) for i in row]
        confs = [lines[i].get('confidence') for i in row if lines[i].get('confidence') is not None]
        joined.append({'text': ' '.join(text(lines[i].get('text')) for i in row),
                       'confidence': min(confs) if confs else None,
                       'polygon': [[min(b[0] for b in boxes), min(b[1] for b in boxes)],
                                   [max(b[2] for b in boxes), min(b[1] for b in boxes)],
                                   [max(b[2] for b in boxes), max(b[3] for b in boxes)],
                                   [min(b[0] for b in boxes), max(b[3] for b in boxes)]],
                       'image_index': first.get('image_index', 0)})
    return joined, owners


def _source_box(key, value, lines, row):
    """OCR line of `row` that holds candidate `value` (so `line_index` keeps pointing into the caller's lines)."""
    for i in row:
        s = text(lines[i].get('text'))
        if (_adjacent_value(key, s) == value) if key in ADJACENT_KEYS else (bool(s) and s in value):
            return i
    return row[-1]


def extract_app(lines):
    """Extraction used by the web app: same-row OCR boxes joined (KI-09), `extract` on lines with restored
    labels (KI-04), name suggestions filtered by `name_like` and adjacent-line candidates (KI-10).
    Candidate `line_index` refers to the input lines. `extract` itself is unchanged for DSC."""
    raw = [{'text': text(x)} if isinstance(x, str) else x for x in lines]
    joined, owners = join_rows(raw)
    restored = restore_label_marks(joined)
    fields = add_adjacent_candidates(restored, extract(restored, name_filter=name_like))
    if not fields['product_name']['value']:
        # Unlabelled name suggestions stay per OCR box (T2.06 behaviour): joined rows only serve label search.
        fields['product_name'] = extract(restore_label_marks(raw), name_filter=name_like)['product_name']
    for key, f in fields.items():
        for c in f['candidates']:
            if isinstance(c.get('line_index'), int):
                c['line_index'] = _source_box(key, c['value'], raw, owners[c['line_index']])
    return fields


def to_query(fields,corrections=None,scope_verified=False):
    """Corrections are user-supplied, never credited to OCR. Scope verified after reading notice."""
    corrections=corrections or {};q={'input_source':'OCR','market':'VN','scope_verified':bool(scope_verified)}
    for k,f in fields.items():q[k]=text(corrections[k]) if k in corrections else f['value'] if f['state']=='AVAILABLE' else ''
    q['suggested_product_names']=fields['product_name'].get('suggestions',[])
    q.update(product_state='AVAILABLE' if text(corrections.get('product_name')) else fields['product_name']['state'],batch_state='AVAILABLE' if text(corrections.get('batch_number')) else fields['batch_number']['state'],identity_verified=bool(text(corrections.get('product_name'))),batch_verified=bool(text(corrections.get('batch_number'))))
    return q
