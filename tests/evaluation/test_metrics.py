import pandas as pd
from src.evaluation.metrics import classification,field_metrics
from src.evaluation.ocr_evaluation import split_manifest

def test_abstention_denominator():
    s=classification([{'truth':1,'status':'MATCHED'},{'truth':1,'status':'UNCERTAIN'},{'truth':0,'status':'NOT_MATCHED'},{'truth':0,'status':'UNCERTAIN'}]);assert s['recall_decided']==1 and s['recall_all_positive']==.5 and s['coverage']==.5
    assert classification([])['precision'] is None
    assert field_metrics([('001',''),('002','002')])['exact_accuracy']==.5

def test_grouped_split_transitive():
    d=pd.DataFrame({'sample_id':['a','b','c','d'],'image_sha256':['x','x','z','w'],'product_key':['p','q','q','']});s=split_manifest(d);assert s.iloc[:3].group.nunique()==1
