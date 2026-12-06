from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.utils.data_utils import batch_key,name_key,iso_date,edit_distance,read_csv
from src.preprocessing.vifoodlabel_preprocessing import classify_date,has_value
from src.preprocessing.recall_preprocessing import prepare_table
from src.preprocessing.image_preprocessing import variants
from PIL import Image

def test_codes():
    assert batch_key(' 0725 ' )=='0725'
    assert batch_key('A-01')!='A01'
    assert batch_key('O1')!='01'
    assert name_key(' Sữa   NAN ')=='sữa nan'
    assert edit_distance('51700017C1','51700017C2')==1

def test_date_semantics():
    assert classify_date('Xem “PRODUCTION CODE” trên bao bì.')[1]=='REFERENCE_ONLY'
    assert classify_date('12 tháng kể từ ngày sản xuất.')[1]=='RELATIVE_DURATION'
    assert classify_date('180326')[1]=='REVIEW_UNPARSED'
    assert classify_date('31/02/2026')[1]=='INVALID_DATE'
    assert classify_date('28. 02. 26')[0]=='2026-02-28'
    assert classify_date('2025/12/13')[0]=='2025-12-13'
    assert iso_date('2026-02-30')==''
    assert not has_value(None)

def test_recall_snapshot():
    raw=read_csv(ROOT/'data/raw/RecallGuard_VN_recalls_v04.csv')
    out=prepare_table(raw,'batch')
    assert len(out)==len(raw)==238
    assert out.matching_eligible_clean.sum()==227
    assert list(out.batch_number)==list(raw.batch_number)
    assert list(out.source_url)==list(raw.source_url)
    assert not out.loc[out.quality_flag=='CONFLICT_MFG','matching_eligible_clean'].any()
    supp=prepare_table(read_csv(ROOT/'data/raw/RecallGuard_VN_bo_sung_v04.csv'),'supplement')
    assert len(supp)==48 and not supp.matching_eligible_clean.any()

def test_variants():
    img=Image.new('RGB',(120,80),'white');v=variants(img)
    assert v['original'].shape==(80,120,3)
    assert all(x.shape==(80,120) for k,x in v.items() if k!='original')

def test_manifest_if_present():
    p=ROOT/'data/processed/vifoodlabel_manifest.csv'
    if p.exists():
        d=read_csv(p);assert len(d)==600 and d.sample_id.is_unique
        assert d.batch_number_gt.eq('').all() and d.recall_ground_truth.eq('UNKNOWN').all()
