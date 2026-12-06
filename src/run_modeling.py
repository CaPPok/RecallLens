"""Generate controlled benchmark or analyze image(s) without a web app."""
import argparse,json
from PIL import Image
from src.utils.data_utils import project_root
from src.evaluation.benchmark import build

def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group();g.add_argument('--images',nargs='+');g.add_argument('--query',help='JSON with independently entered fields for snapshot matching');p.add_argument('--device',default='cpu');p.add_argument('--variant',default='original');p.add_argument('--corrections',help='JSON file with independently verified field values');p.add_argument('--scope-verified',action='store_true');a=p.parse_args();root=project_root()
    if a.query:
        from src.modeling.matching import RecallMatcher
        with open(a.query,encoding='utf-8') as f:q=json.load(f)
        print(json.dumps(RecallMatcher.from_root(root).match(q),ensure_ascii=False,indent=2));return
    if not a.images:print(build(root).split.value_counts().to_string());return
    from src.modeling.ocr import RapidEngine
    from src.modeling.matching import RecallMatcher
    from src.modeling.pipeline import analyze_images
    corrections=json.load(open(a.corrections,encoding='utf-8')) if a.corrections else None
    ims=[]
    for path in a.images:
        with Image.open(path) as im:ims.append(im.copy())
    print(json.dumps(analyze_images(RapidEngine(a.device),RecallMatcher.from_root(root),ims,a.variant,corrections,a.scope_verified),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
