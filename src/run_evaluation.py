import argparse
from src.utils.data_utils import project_root

def main():
    p=argparse.ArgumentParser();p.add_argument('--task',choices=['matching','ocr','all'],default='matching');p.add_argument('--device',default='cpu');p.add_argument('--limit',type=int);p.add_argument('--audit');p.add_argument('--vifood-source');a=p.parse_args();root=project_root()
    if a.task in ('matching','all'):
        from src.evaluation.matching_evaluation import run
        print(run(root).to_string(index=False))
    if a.task in ('ocr','all'):
        from src.evaluation.ocr_evaluation import run
        print(run(root,device=a.device,limit=a.limit,audit_path=a.audit,source=a.vifood_source))
if __name__=='__main__':main()
