"""Chạy tiền xử lý, không chạy EDA."""
import argparse
import sys
from pathlib import Path
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.utils.data_utils import project_root
from src.preprocessing.recall_preprocessing import run as run_recall
from src.preprocessing.vifoodlabel_preprocessing import run as run_vifood


def run_preprocessing(root, dataset='all', vifood_source=None):
    root = Path(root)
    if dataset in ('recall','all'):
        main, clean, review, supplement = run_recall(root)
        print(f'Recall: {len(main)} dòng, {len(clean)} đủ điều kiện sơ bộ, {len(review)} cần kiểm tra, {len(supplement)} bổ sung.')
    if dataset in ('vifoodlabel','all'):
        df=run_vifood(root,vifood_source)
        print(f'ViFoodLabel: {len(df)} dòng manifest.')


def parser(description, source=True):
    p=argparse.ArgumentParser(description=description)
    p.add_argument('--dataset',choices=['recall','vifoodlabel','all'],default='all')
    if source:p.add_argument('--vifood-source',help='Đường dẫn ZIP hoặc thư mục ảnh/labels')
    return p

if __name__=='__main__':
    args=parser(__doc__).parse_args()
    run_preprocessing(project_root(),args.dataset,args.vifood_source)
