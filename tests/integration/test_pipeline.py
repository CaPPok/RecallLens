from PIL import Image
from src.modeling.pipeline import analyze_images
from src.modeling.matching import RecallMatcher
class Stub:
    def recognize(self,arr):return [{'text':'Tên sản phẩm: Alpha','confidence':.9,'polygon':[]},{'text':'LOT: 0012','confidence':.8,'polygon':[]}]
def test_integration_stub():
    m=RecallMatcher([dict(record_id='X',product_name='Alpha',product_key='alpha',batch_number='0012',batch_key='0012',recall_scope='SPECIFIC_BATCH',source_url='fixture')],[],[])
    d=analyze_images(Stub(),m,[Image.new('RGB',(64,64))],corrections={'product_name':'Alpha','batch_number':'0012'},scope_verified=True)
    assert d['decision']['status']=='MATCHED' and d['decision']['evidence'][0]['source_url']=='fixture'
    assert d['fields']['batch_number']['value']=='0012'
