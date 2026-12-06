"""Chạy EDA trên dữ liệu đã tiền xử lý."""
import argparse
import json
import sys
from pathlib import Path
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.utils.data_utils import project_root
from src.eda.recall_eda import recall_eda
from src.eda.vifoodlabel_eda import vifood_eda


def run_eda(root,dataset='all'):
    root=Path(root); processed=root/'data/processed'
    selected=[]
    if dataset in ('recall','all'):
        selected.append(('recall',recall_eda,['recall_batch_all.csv','recall_batch_clean.csv','recall_batch_review.csv','recall_supplement.csv']))
    if dataset in ('vifoodlabel','all'):
        selected.append(('vifoodlabel',vifood_eda,['vifoodlabel_manifest.csv']))
    for name,_,files in selected:
        missing=[f for f in files if not (processed/f).is_file()]
        if missing:raise FileNotFoundError(f"Thiếu {missing}. Chạy python -m src.run_preprocessing --dataset {name} trước.")
    results={name:func(root) for name,func,_ in selected}
    print(json.dumps(results,ensure_ascii=False,indent=2))
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dataset',choices=['recall','vifoodlabel','all'],default='all')
    args=p.parse_args();run_eda(project_root(),args.dataset)
