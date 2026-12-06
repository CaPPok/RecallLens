from src.modeling.matching import RecallMatcher
from src.modeling.extraction import extract,to_query

def record(n='Alpha',b='0012',id='r1',**kw):
    from src.utils.data_utils import name_key
    return dict(product_name=n,product_key=name_key(n),batch_key=b,batch_number=b,record_id=id,recall_scope='SPECIFIC_BATCH',**kw)
def test_exact_and_near():
    m=RecallMatcher([record(),record('Beta','0012','r2')],[],[])
    q=dict(product_name='Alpha',batch_number='0012',scope_verified=True)
    assert m.match(q,'M1')['status']=='MATCHED'
    assert m.match(dict(q,batch_number='0013'),'M0')['status']=='MATCHED'
    assert m.match(dict(q,batch_number='0013'),'M1')['status']=='NOT_MATCHED'
    assert m.match(dict(q,batch_number='0013'),'M2')['status']=='UNCERTAIN'
    assert m.match(dict(q,product_name='Beta'),'M2')['evidence'][0]['record_id']=='r2'
    assert m.match(dict(q,batch_number=''),'M2')['status']=='UNCERTAIN'
    assert m.match(dict(q,scope_verified=False))['status']=='UNCERTAIN'
def test_review_and_conflict():
    m=RecallMatcher([record(manufacturer_key='factory')],[record('Gamma','0001','r3')],[])
    q=dict(product_name='Alpha',batch_number='0012',manufacturer='other',scope_verified=True)
    assert m.match(q)['reason']=='ATTRIBUTE_CONFLICT'
    assert m.match(dict(q,product_name='Gamma',batch_number='0001'))['reason']=='SOURCE_REVIEW_REQUIRED'
def test_extract_no_inference():
    f=extract(['Tên sản phẩm: Alpha','LOT: 0012','HSD: 31/12/2026','NSX: Xem trên bao bì'])
    assert f['batch_number']['value']=='0012'
    assert f['expiry_date']['value']=='2026-12-31'
    assert f['manufacture_date']['state']=='REFERENCE_ONLY'
    m=RecallMatcher([record()],[],[])
    assert m.match(to_query(f,scope_verified=True))['status']=='UNCERTAIN'
    assert m.match(to_query(f,{'product_name':'Alpha','batch_number':'0012'},True))['status']=='MATCHED'
    assert extract(['LOT: 0012','LOT: 0013'])['batch_number']['state']=='AMBIGUOUS'
    assert extract(['HSD 12 tháng kể từ NSX'])['batch_number']['value']==''
def test_all_batch_scope():
    r=record();r.update(recall_scope='ALL_BATCHES',batch_key='')
    m=RecallMatcher([],[],[r]);q={'product_name':'Alpha','scope_verified':True}
    assert m.match(q)['status']=='UNCERTAIN'
    assert m.match(dict(q,identity_verified=True))['status']=='MATCHED'

def test_verified_near_negative():
    m=RecallMatcher([record()],[],[])
    q=dict(product_name='Alpha',batch_number='0013',scope_verified=True,identity_verified=True,batch_verified=True)
    assert m.match(q)['status']=='NOT_MATCHED'
    assert m.match(dict(q,identity_verified=False))['status']=='UNCERTAIN'
