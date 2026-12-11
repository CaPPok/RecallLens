"""Snapshot matching. Fuzzy candidates are never proof of identity or batch."""
from pathlib import Path
from difflib import SequenceMatcher
from src.utils.data_utils import read_csv, name_key, batch_key, iso_date, edit_distance, true, text

METHODS=('M0','M1','M2')
SNAPSHOT='2026-12-06'

def similarity(a,b):
    return SequenceMatcher(None,a,b,autojunk=False).ratio() if a and b else 0.

def evidence(r):
    return {k:r.get(k,'') for k in ('record_id','recall_id','product_name','batch_number','manufacturer','responsible_company','package_size','manufacture_date_norm','expiry_date_norm','recall_scope','geographic_scope','document_number','source_url','source_locator','status_as_of_snapshot','recall_reason')}

class RecallMatcher:
    def __init__(self, clean, review, supplement):
        self.clean=list(clean); self.review=list(review); self.supplement=list(supplement)
        self.all=self.clean+self.review+self.supplement
    @classmethod
    def from_root(cls,root):
        p=Path(root)/'data/processed'
        return cls(*(read_csv(p/n).to_dict('records') for n in ('recall_batch_clean.csv','recall_batch_review.csv','recall_supplement.csv')))
    def _candidates(self, q, n, b):
        if not n:
            suggested=[]
            names=[name_key(x) for x in q.get('suggested_product_names',[]) if name_key(x)]
            for r in self.all:
                ns=max((similarity(x,r['product_key']) for x in names),default=0)
                bd=edit_distance(b.upper(),r['batch_key'].upper()) if b and r['batch_key'] else None
                if ns>=.85 and (not b or bd is not None and bd<=1):suggested.append(dict(evidence(r),name_similarity=round(ns,4),batch_edit_distance=bd))
            suggested.sort(key=lambda r:(-r['name_similarity'],r['batch_edit_distance'] if r['batch_edit_distance'] is not None else 999,r['record_id']))
            return suggested[:10]
        candidates=[]
        for r in self.all:
            ns=similarity(n,r['product_key']); rb=r['batch_key']
            bd=edit_distance(b.upper(),rb.upper()) if b and rb else None
            # Fixed, documented thresholds; no test tuning. Near-batch only for similar identity.
            if (r['product_key']==n and (not b or not rb or bd is not None and bd<=1)) or (ns>=.85 and (not b or bd is not None and bd<=1)):
                candidates.append(dict(evidence(r),name_similarity=round(ns,4),batch_edit_distance=bd))
        candidates.sort(key=lambda r:(-r['name_similarity'],r['batch_edit_distance'] if r['batch_edit_distance'] is not None else 999,r['record_id']))
        return candidates[:10]

    def _conflicts(self, q, r):
        for field,col in [('manufacturer','manufacturer_key'),('package_size','package_key')]:
            if name_key(q.get(field)) and r.get(col) and name_key(q[field])!=r[col]: return True
        for field in ('manufacture_date','expiry_date'):
            if q.get(field) and (not iso_date(q[field]) or (r.get(field+'_norm') and q[field]!=r[field+'_norm'])): return True
        if q.get('responsible_company') and r.get('responsible_company') and name_key(q['responsible_company'])!=name_key(r['responsible_company']): return True
        return False

    def _guard(self, q, named, supp, b, review_ids):
        return None

    def match(self,query,method='M2'):
        if method not in METHODS: raise ValueError(method)
        q=dict(query); n=name_key(q.get('product_name')); b=batch_key(q.get('batch_number'))
        def result(status,reason,rows=(),candidates=()):
            return {'method':method,'status':status,'reason':reason,'snapshot':SNAPSHOT,'evidence':[evidence(r) for r in rows], 'candidates':list(candidates),'disclaimer':'Đối chiếu snapshot chọn lọc; không xác nhận an toàn hay trạng thái thu hồi hiện tại.'}
        candidates = self._candidates(q, n, b) if method == 'M2' else []
        if not n:
            return result('UNCERTAIN','MISSING_OR_UNVERIFIED_PRODUCT',candidates=candidates)
        # Baseline deliberately ignores batch and other conditions; main table only.
        if method=='M0':
            hit=[r for r in self.clean if r['product_key']==n]
            return result('MATCHED' if hit else 'NOT_MATCHED','NAME_ONLY_BASELINE',hit)
        named=[r for r in self.all if r['product_key']==n]
        review_ids={r['record_id'] for r in self.review}
        clean_ids={r['record_id'] for r in self.clean}
        def flag(k): return q.get(k) is True or true(q.get(k))
        # Never accept ambiguous/invalid field extraction as exact evidence.
        if q.get('product_state') not in (None,'','AVAILABLE') or q.get('batch_state') not in (None,'','AVAILABLE','MISSING','NOT_VISIBLE'):
            return result('UNCERTAIN','AMBIGUOUS_INPUT',candidates=candidates[:10])
        if q.get('market') and name_key(q['market'])!='vn': return result('UNCERTAIN','MARKET_NOT_VERIFIED',candidates=candidates[:10])
        # All-batch/conditional notices are separate, scope must be confirmed explicitly.
        supp=[r for r in named if r['recall_scope']!='SPECIFIC_BATCH']
        guard = self._guard(q, named, supp, b, review_ids)
        if guard:
            reason, rows = guard
            return result("UNCERTAIN", reason, rows, candidates)
        if supp:
            if any(r['recall_scope']!='ALL_BATCHES' for r in supp): return result('UNCERTAIN','CONDITIONAL_SCOPE_REVIEW',supp,candidates[:10])
            if not flag('scope_verified') or not flag('identity_verified'): return result('UNCERTAIN','VERIFY_PRODUCT_AND_LOCAL_SCOPE',supp,candidates[:10])
            if len(supp)!=1: return result('UNCERTAIN','MULTIPLE_SCOPE_RECORDS',supp,candidates[:10])
            return result('MATCHED','ALL_BATCHES_SCOPE_VERIFIED',supp,candidates[:10])
        if not b: return result('UNCERTAIN','MISSING_BATCH',candidates=candidates[:10])
        if q.get('batch_state') in ('MISSING','NOT_VISIBLE'): return result('UNCERTAIN','MISSING_BATCH',candidates=candidates[:10])
        exact=[r for r in named if r['batch_key']==b]
        if any(r['record_id'] in review_ids for r in exact): return result('UNCERTAIN','SOURCE_REVIEW_REQUIRED',exact,candidates[:10])
        hit=[r for r in exact if r['record_id'] in clean_ids]
        if hit:
            # Optional attributes only compare when provided and documented. Conflicts abstain.
            compatible=[r for r in hit if not self._conflicts(q, r)]
            if not compatible: return result('UNCERTAIN','ATTRIBUTE_CONFLICT',hit,candidates[:10])
            if len(compatible)>1: return result('UNCERTAIN','MULTIPLE_EXACT_RECORDS',compatible,candidates[:10])
            # The snapshot contains geographic/importer restrictions; explicitly confirm scope.
            if not flag('scope_verified'): return result('UNCERTAIN','VERIFY_NOTICE_SCOPE',compatible,candidates[:10])
            # OCR-derived identity/lot require user confirmation; benchmark text is separate.
            if method=='M2' and q.get('input_source')=='OCR' and not (flag('identity_verified') and flag('batch_verified')):
                return result('UNCERTAIN','VERIFY_OCR_IDENTITY_AND_BATCH',compatible,candidates[:10])
            return result('MATCHED','EXACT_IDENTITY_BATCH_SCOPE',compatible,candidates[:10])
        if method=='M2' and named and flag('identity_verified') and flag('batch_verified') and flag('scope_verified'):
            return result('NOT_MATCHED','VERIFIED_LOT_ABSENT_FROM_SNAPSHOT',candidates=candidates[:10])
        if method=='M2' and candidates: return result('UNCERTAIN','NEAR_CANDIDATES_VERIFY',candidates=candidates[:10])
        if method=='M2' and q.get('input_source')=='OCR' and not (flag('identity_verified') and flag('batch_verified')): return result('UNCERTAIN','VERIFY_OCR_FIELDS',candidates=candidates[:10])
        return result('NOT_MATCHED','NO_EXACT_RECORD_IN_SNAPSHOT',candidates=candidates[:10])
