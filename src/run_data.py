"""Chạy pipeline tiền xử lý và EDA, không cần OCR hoặc GPU."""
import sys
from pathlib import Path
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.utils.data_utils import project_root
from src.run_preprocessing import parser,run_preprocessing
from src.run_eda import run_eda

if __name__=='__main__':
    args=parser(__doc__).parse_args();root=project_root()
    run_preprocessing(root,args.dataset,args.vifood_source)
    run_eda(root,args.dataset)
