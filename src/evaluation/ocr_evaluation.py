"""Grouped dev/test OCR experiment. Label proxy != verified visible text; no fake OCR scores."""
from pathlib import Path
import io,json,time,zipfile,hashlib
from contextlib import nullcontext
from collections import defaultdict
import pandas as pd
from PIL import Image
from src.utils.data_utils import read_csv,write_csv,name_key,text,true,iso_date,batch_key
from src.preprocessing.vifoodlabel_preprocessing import find_archive,index_members
from src.preprocessing.image_preprocessing import variants
from src.modeling.extraction import extract,to_query
from src.modeling.ocr import MODEL_NAME, MODEL_CONFIG
from src.modeling.matching import RecallMatcher
from src.evaluation.metrics import field_metrics,classification,ratio
from src.evaluation.benchmark import split_key

VARIANTS=['original','gray_resize','clahe','adaptive_threshold']

def split_manifest(df):
    # Union connected components of repeated image hash OR nonempty product key.
    ids=list(df.sample_id);parent={x:x for x in ids}
    def find(x):
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    for col in ('image_sha256','product_key'):
        for k,g in df.groupby(col):
            if not k:continue
            seq=list(g.sample_id);a=find(seq[0])
            for x in seq[1:]:parent[find(x)]=a
    groups=defaultdict(list)
    for x in ids:groups[find(x)].append(x)
    keys={x:min(xs) for xs in groups.values() for x in xs}
    d=df.copy();d['group']=d.sample_id.map(keys);d['split']=d.group.map(split_key);return d

def make_audit(root,df):
    p=root/'data/benchmark/ocr_audit_template.csv'
    if not p.exists():
        a=df[['sample_id','image_member','split','group']].copy()
        for k in ['reviewer','evidence_note','product_name_gt','batch_number_gt','manufacture_date_gt','expiry_date_gt','recall_evidence','source_record_id']:a[k]=''
        for k in ['name_visible','batch_visible','mfg_visible','expiry_visible','scope_verified']:a[k]='UNKNOWN'
        a['recall_truth']='UNKNOWN';write_csv(a,p)
    return p

def label_rows(df,audit):
    out=[]
    for r in df.to_dict('records'):
        a=audit.get(r['sample_id'],{})
        verified=bool(a.get('reviewer') and a.get('evidence_note'))
        row=dict(r)
        for field,visible,col in [('product_name','name_visible','product_name_raw'),('batch_number','batch_visible',None),('manufacture_date','mfg_visible','mfg_date_norm'),('expiry_date','expiry_visible','expiry_date_norm')]:
            value=text(a.get(field+'_gt')) if verified and true(a.get(visible)) else ''
            if field.endswith('_date') and value:value=iso_date(value)
            row[field+'_visible_gt']=value
            row[field+'_proxy_gt']=r.get(col,'') if col else ''
        row['recall_truth_verified']=a.get('recall_truth','UNKNOWN') if verified and a.get('recall_evidence') and (a.get('recall_truth')!='1' or a.get('source_record_id')) and true(a.get('scope_verified')) and row['product_name_visible_gt'] and row['batch_number_visible_gt'] else 'UNKNOWN'
        row['scope_verified']=verified and true(a.get('scope_verified'))
        out.append(row)
    return out

def summarize(rows):
    ok=[r for r in rows if not r['error']];out={'n_images':len(rows),'n_errors':len(rows)-len(ok),'mean_latency_ms':ratio(sum(r['latency_ms'] for r in rows),len(rows))}
    for typ in ('proxy','visible'):
        for field,normalizer in [('product_name',name_key),('batch_number',batch_key),('manufacture_date',text),('expiry_date',text)]:
            out[f'{typ}_{field}']=field_metrics([(r[field+'_'+typ+'_gt'],r[field+'_pred']) for r in rows],normalizer)
    labelled=[r for r in rows if r['product_name_proxy_gt']]
    out['proxy_name_text_containment']=ratio(sum(r['name_text_contains_proxy'] for r in labelled),len(labelled))
    out['proxy_name_count']=len(labelled);return out

def choose(dev):
    # Choose on dev only; use verified visible lot if >=10 images, otherwise label-name text containment proxy.
    def key(v):
        s=dev[v];b=s['visible_batch_number'];x=b['exact_accuracy'] if b['n']>=10 else s['proxy_name_text_containment'];return (x if x is not None else -1,-s['n_errors'],-VARIANTS.index(v))
    return max(dev,key=key)

def run(root,device='cpu',limit=None,audit_path=None,source=None,engine=None):
    root=Path(root);df=split_manifest(read_csv(root/'data/processed/vifoodlabel_manifest.csv'));template=make_audit(root,df)
    audit={}
    if audit_path:
        a=read_csv(audit_path)
        if a.sample_id.duplicated().any() or not set(a.sample_id)<=set(df.sample_id):raise ValueError('Audit contains duplicate or unknown sample IDs')
        audit={r['sample_id']:r for r in a.to_dict('records')}
    df=df[(df.image_status=='OK')&(df.label_status=='OK')].copy()
    if limit is not None:
        if limit<2:raise ValueError('--limit >= 2')
        # Smoke test only, sample from both splits deterministically.
        df=pd.concat([df[df.split=='development'].head(max(1,limit//2)),df[df.split=='test'].head(max(1,limit-limit//2))])
    out=root/'artifacts/metrics'/('ocr' if limit is None else f'ocr_smoke_{limit}');out.mkdir(parents=True,exist_ok=True)
    write_csv(df[['sample_id','group','split','image_sha256']],out/'split.csv')
    if engine is None:
        from src.modeling.ocr import RapidEngine
        engine=RapidEngine(device)
    matcher=RecallMatcher.from_root(root);src=Path(source) if source else find_archive(root)
    all_rows=[];e2e=[];summaries=[];labels=label_rows(df,audit)
    with (zipfile.ZipFile(src) if src.is_file() else nullcontext()) as z, (out/'ocr_lines.jsonl').open('w',encoding='utf-8') as raw:
        names=z.namelist() if z else [p.relative_to(src).as_posix() for p in src.rglob('*') if p.is_file()];images,_=index_members(names)
        def phase(split,vs):
            rows=[]
            for r in [x for x in labels if x['split']==split]:
                sid=r['sample_id'];t=time.perf_counter();blob=z.read(images[sid]) if z else (src/images[sid]).read_bytes()
                if hashlib.sha256(blob).hexdigest()!=r['image_sha256']:raise ValueError(f'Image hash mismatch: {sid}')
                with Image.open(io.BytesIO(blob)) as im:vv=variants(im)
                for v in vs:
                    t=time.perf_counter();err='';lines=[]
                    try:lines=engine.recognize(vv[v]);fields=extract(lines)
                    except Exception as ex:err=f'{type(ex).__name__}: {ex}';fields=extract([])
                    rec={k:r[k] for k in r if k.endswith('_gt')};rec.update(sample_id=sid,split=split,variant=v,error=err,latency_ms=(time.perf_counter()-t)*1000,**{k+'_pred':fields[k]['value'] for k in ('product_name','batch_number','manufacture_date','expiry_date')})
                    txt=name_key(' '.join(l['text'] for l in lines));gt=name_key(r['product_name_proxy_gt']);rec['name_text_contains_proxy']=bool(gt and gt in txt);rows.append(rec)
                    raw.write(json.dumps({'sample_id':sid,'split':split,'variant':v,'lines':lines,'fields':fields,'error':err},ensure_ascii=False)+'\n');raw.flush()
                    if r['recall_truth_verified'] in ('0','1'):
                        q=to_query(fields,scope_verified=r['scope_verified'])
                        for method in ('M0','M1','M2'):
                            d=matcher.match(q,method);e2e.append(dict(sample_id=sid,split=split,variant=v,method=method,truth=int(r['recall_truth_verified']),status=d['status'],reason=d['reason']))
                        # Oracle completion is simulation, not observed human assistance.
                        corrected={k:r[k+'_visible_gt'] for k in ('product_name','batch_number','manufacture_date','expiry_date') if r[k+'_visible_gt']}
                        d=matcher.match(to_query(fields,corrected,scope_verified=r['scope_verified']),'M2');e2e.append(dict(sample_id=sid,split=split,variant=v,method='M2_ORACLE_ASSISTED',truth=int(r['recall_truth_verified']),status=d['status'],reason=d['reason']))
                print(f'OCR {split} {sid}: {len(vs)} variants',flush=True)
            all_rows.extend(rows);s={v:summarize([r for r in rows if r['variant']==v]) for v in vs};summaries.extend(dict(split=split,variant=v,**x) for v,x in s.items());return s
        dev=phase('development',VARIANTS);selected=choose(dev);phase('test',list(dict.fromkeys(['original',selected])))
    write_csv(pd.DataFrame(all_rows),out/'predictions.csv')
    es=[]
    if e2e:
        e=pd.DataFrame(e2e);write_csv(e,out/'end_to_end_predictions.csv')
        for (split,v,m),g in e.groupby(['split','variant','method']):es.append(dict(split=split,variant=v,method=m,**classification(g.to_dict('records'))))
        write_csv(pd.DataFrame(es),out/'end_to_end_summary.csv')
    import importlib.metadata as md
    versions={}
    for pkg in ['rapidocr','onnxruntime','opencv-python-headless','numpy']:
        try:versions[pkg]=md.version(pkg)
        except md.PackageNotFoundError:pass
    report=dict(smoke_only=limit is not None,model=MODEL_NAME if engine.__class__.__name__=='RapidEngine' else 'injected engine (not a verified RapidOCR run)',model_config=MODEL_CONFIG if engine.__class__.__name__=='RapidEngine' else None,device=device,versions=versions,selected_variant=selected,selection='dev visible lot exact if n>=10 else proxy name containment; ties fewer errors then original',n_images=len(df),audit_file=str(audit_path) if audit_path else None,results=summaries,end_to_end=es,end_to_end_status='MEASURED_ON_AUDITED_SUBSET' if es else 'NO_VERIFIED_RECALL_LABELS',limitations='JSON name/date labels may not appear literally in image; proxy not full OCR transcription. No batch metric without manual visible GT. Oracle is simulated.')
    (out/'summary.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    import matplotlib.pyplot as plt
    chart=[]
    for s in summaries:
        chart.append(dict(split=s['split'],variant=s['variant'],name_containment=s['proxy_name_text_containment'],name_exact=s['proxy_product_name']['exact_accuracy'],mfg_exact=s['proxy_manufacture_date']['exact_accuracy'],expiry_exact=s['proxy_expiry_date']['exact_accuracy'],batch_exact=s['visible_batch_number']['exact_accuracy']))
    c=pd.DataFrame(chart);write_csv(c,out/'variant_comparison.csv');f=root/'artifacts/figures'/out.name;f.mkdir(parents=True,exist_ok=True)
    c.set_index(['split','variant'])[['name_containment','name_exact','mfg_exact','expiry_exact']].plot.bar(figsize=(11,5),ylim=(0,1));plt.title('OCR label proxy — not verified full transcription');plt.tight_layout();plt.savefig(f/'variant_comparison.png',dpi=150);plt.close()
    if all(r['error'] for r in all_rows):raise RuntimeError(f'Every OCR attempt failed. See {out}/predictions.csv')
    return {'output':str(out),'selected_variant':selected,'end_to_end_status':report['end_to_end_status'],'images':len(df)}
