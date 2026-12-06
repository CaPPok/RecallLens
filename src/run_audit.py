"""Create a blank manual audit template; no labels are inferred."""
from src.utils.data_utils import project_root,read_csv
from src.evaluation.ocr_evaluation import make_audit,split_manifest
if __name__=='__main__':
    root=project_root();print(make_audit(root,split_manifest(read_csv(root/'data/processed/vifoodlabel_manifest.csv'))))
