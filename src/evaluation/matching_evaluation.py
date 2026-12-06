from pathlib import Path
import json,time
import pandas as pd
from src.utils.data_utils import write_csv
from src.modeling.matching import RecallMatcher,METHODS
from src.evaluation.benchmark import build
from src.evaluation.metrics import classification

def run(root):
    df=build(root);matcher=RecallMatcher.from_root(root);out=root/'artifacts/metrics/matching';out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for r in df.to_dict('records'):
        for method in METHODS:
            t=time.perf_counter();d=matcher.match(r,method);elapsed=(time.perf_counter()-t)*1000
            rows.append(dict(case_id=r['case_id'],split=r['split'],scenario=r['scenario'],truth=r['truth'],method=method,status=d['status'],reason=d['reason'],candidate_count=len(d['candidates']),true_record_in_candidates=any(x['record_id']==r['source_record_id'] for x in d['candidates']),evidence_ids='|'.join(x['record_id'] for x in d['evidence']),latency_ms=elapsed))
            if method=='M2':
                # Oracle completion models user supplying true text on uncertain cases, NOT OCR or measured user behavior.
                assisted=matcher.match(dict(r,product_name=r['truth_product_name'],batch_number=r['truth_batch_number'],identity_verified=True,batch_verified=True),'M2') if d['status']=='UNCERTAIN' else d
                rows.append(dict(case_id=r['case_id'],split=r['split'],scenario=r['scenario'],truth=r['truth'],method='M2_ORACLE_ASSISTED',status=assisted['status'],reason=assisted['reason'],candidate_count=len(assisted['candidates']),intervention=d['status']=='UNCERTAIN',latency_ms=None))
    pred=pd.DataFrame(rows);write_csv(pred,out/'predictions.csv');summary=[]
    for (split,method),g in pred.groupby(['split','method']):
        summary.append(dict(split=split,method=method,**classification(g.to_dict('records'))))
    by=[]
    for (split,method,scenario),g in pred.groupby(['split','method','scenario']):by.append(dict(split=split,method=method,scenario=scenario,**classification(g.to_dict('records'))))
    metrics=pd.DataFrame(summary);write_csv(metrics,out/'summary.csv');write_csv(pd.DataFrame(by),out/'by_scenario.csv');write_csv(pred[((pred.truth==1)&(pred.status!='MATCHED'))|((pred.truth==0)&(pred.status!='NOT_MATCHED'))],out/'errors_and_abstentions.csv')
    (out/'protocol.json').write_text(json.dumps({'origin':'CONTROLLED_TEXT','thresholds':{'name_similarity':.85,'batch_edit_distance':1},'split':'product_key hash; snapshot-derived, not independent','cases':len(df),'split_counts':df.split.value_counts().to_dict(),'oracle_assisted':'simulated ground truth completion, not user study','warning':'Identical observations can have opposite truth; near match cannot resolve without evidence.'},ensure_ascii=False,indent=2),encoding='utf-8')
    import matplotlib.pyplot as plt
    f=root/'artifacts/figures/matching';f.mkdir(parents=True,exist_ok=True)
    test=metrics[metrics.split=='test'].set_index('method');test[['coverage','recall_all_positive','false_alert_rate_all_negative']].plot.bar(figsize=(10,5),ylim=(0,1));plt.ylabel('Rate');plt.title('Controlled text benchmark — test');plt.tight_layout();plt.savefig(f/'test_metrics.png',dpi=150);plt.close()
    return metrics
