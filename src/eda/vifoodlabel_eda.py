"""EDA ảnh và nhãn ViFoodLabel, không suy diễn ground truth."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.utils.data_utils import read_csv, write_csv, true, edit_distance
from src.eda.visualization import bar, hist, count_table, dump_json, save_fig, numeric_analysis, categorical_analysis, grouped_boxplot

def vifood_eda(root):
    root=Path(root);p=root/'data/processed';f=root/'artifacts/figures/vifoodlabel';m=root/'artifacts/metrics/vifoodlabel';m.mkdir(parents=True,exist_ok=True)
    df=read_csv(p/'vifoodlabel_manifest.csv');valid=df[df.image_status=='OK'];paired=df[(df.pair_status=='PAIRED')&(df.image_status=='OK')&(df.label_status=='OK')]
    fields=['product_name','ingredient','additive','warning','nutrition','origin','net_weight','mfg_date','expiry_date']
    full=pd.DataFrame({'field':fields,'present':[int(paired[k+'_present'].map(true).sum()) for k in fields]});full['missing']=len(paired)-full.present;full['present_pct']=100*full.present/len(paired) if len(paired) else 0
    write_csv(full,m/'label_completeness.csv');bar(full.set_index('field').present_pct.sort_values(ascending=False),'ViFoodLabel — trường nhãn không trống',f/'01_label_completeness.png','Tỷ lệ (%)')
    states=['AVAILABLE','REFERENCE_ONLY','RELATIVE_DURATION','REVIEW_UNPARSED','INVALID_DATE','MISSING'];state_counts=pd.DataFrame({k:paired[k+'_state'].value_counts().reindex(states,fill_value=0) for k in ['mfg_date','expiry_date']});write_csv(state_counts.rename_axis('state').reset_index(),m/'date_states.csv')
    fig,ax=plt.subplots(figsize=(9,5));state_counts.plot.bar(ax=ax,rot=25);ax.set(title='Giá trị ngày và dữ liệu thiếu ngữ nghĩa',ylabel='Số ảnh',xlabel='Trạng thái nhãn');ax.grid(axis='y',alpha=.2);save_fig(fig,f/'02_date_states.png')
    formats=[]
    for k in ['mfg_date','expiry_date']:
        c=paired.loc[paired[k+'_state']=='AVAILABLE',k+'_format'].value_counts();formats.extend({'field':k,'format':fmt,'count':int(n)} for fmt,n in c.items())
    write_csv(pd.DataFrame(formats,columns=['field','format','count']),m/'date_formats.csv')
    for col,title,xlabel,file in [('megapixels','Độ phân giải ảnh','Megapixel','03_megapixels'),('gray_mean','Độ sáng trung bình (grayscale resize)','Mức xám 0–255','04_brightness'),('gray_std','Độ tương phản toàn ảnh (proxy)','Độ lệch chuẩn mức xám','05_contrast'),('laplacian_var','Độ sắc nét tương đối (proxy)','Phương sai Laplacian','06_sharpness')]:hist(valid[col],title,xlabel,f/(file+'.png'))
    ori=count_table(valid.orientation,m/'orientation.csv','orientation');bar(ori,'Hướng ảnh — sau xử lý EXIF',f/'07_orientation.png','Số ảnh')
    dims=valid.groupby(['width','height']).size().rename('count').reset_index().sort_values('count',ascending=False);write_csv(dims,m/'image_dimensions.csv')
    candidate=valid.assign(score=pd.to_numeric(valid.laplacian_var,errors='coerce')).sort_values('score').head(30);write_csv(candidate[['sample_id','image_member','gray_mean','gray_std','laplacian_var']],m/'low_sharpness_candidates.csv')
    date_review=paired[(paired.mfg_date_state.isin(['REVIEW_UNPARSED','INVALID_DATE']))|(paired.expiry_date_state.isin(['REVIEW_UNPARSED','INVALID_DATE']))|(paired.date_order_issue!='')];write_csv(date_review[['sample_id','mfg_date_raw','mfg_date_norm','mfg_date_state','expiry_date_raw','expiry_date_norm','expiry_date_state','date_order_issue']],m/'date_review_queue.csv')
    names=paired[paired.product_key!=''].groupby('product_key').agg(count=('sample_id','size'),sample_ids=('sample_id',lambda x:' | '.join(x))).reset_index().sort_values('count',ascending=False);write_csv(names,m/'product_name_groups.csv')
    stats={'samples':len(df),'paired_valid':len(paired),'valid_images':len(valid),'name_label_available':int(paired.product_key.ne('').sum()),'distinct_product_keys':int(paired.loc[paired.product_key!='','product_key'].nunique()),'batch_labels_available':int(paired.batch_number_gt.ne('').sum()),'batch_visibility_assessed':int(paired.batch_visibility.ne('NOT_ASSESSED').sum()),'mfg_states':{s:int(state_counts.loc[s,'mfg_date']) for s in states},'expiry_states':{s:int(state_counts.loc[s,'expiry_date']) for s in states},'date_order_issues':int(paired.date_order_issue.ne('').sum()),'duplicate_image_rows':int(valid.duplicate_image_candidate.map(true).sum()),'median_width':float(pd.to_numeric(valid.width).median()),'median_height':float(pd.to_numeric(valid.height).median()),'median_laplacian_var':float(pd.to_numeric(valid.laplacian_var).median())}
    features = valid.copy()
    for col in ['width','height','megapixels','aspect_ratio','gray_mean','gray_std','laplacian_var','dark_fraction','bright_fraction']:
        features[col] = pd.to_numeric(features[col], errors='coerce')
    numeric_cols = ['width','height','megapixels','aspect_ratio','gray_mean','gray_std','laplacian_var','dark_fraction','bright_fraction']
    write_csv(features[['sample_id', *numeric_cols]],m/'numeric_features.csv')
    numeric_analysis(features,numeric_cols,'sample_id',f,m,[('gray_mean','gray_std'),('megapixels','laplacian_var'),('gray_std','laplacian_var')])
    categorical_analysis(paired,'mfg_date_state','expiry_date_state',f,m)
    categorical_analysis(paired,'orientation','product_name_present',f,m)
    grouped_boxplot(features,'orientation','laplacian_var',f/'box_sharpness_by_orientation.png')
    dump_json(stats,m/'summary.json');return stats
