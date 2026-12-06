"""EDA dữ liệu thu hồi theo hồ sơ nguồn."""
from itertools import combinations
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.utils.data_utils import read_csv, write_csv, true, edit_distance
from src.eda.visualization import bar, hist, count_table, dump_json, save_fig, numeric_analysis, categorical_analysis, grouped_boxplot

def recall_eda(root):
    root=Path(root);p=root/'data/processed';f=root/'artifacts/figures/recall';m=root/'artifacts/metrics/recall';m.mkdir(parents=True,exist_ok=True)
    main=read_csv(p/'recall_batch_all.csv');clean=read_csv(p/'recall_batch_clean.csv');review=read_csv(p/'recall_batch_review.csv');supp=read_csv(p/'recall_supplement.csv')
    cols=['product_name','batch_number','manufacture_date_norm','expiry_date_norm','manufacturer','responsible_company','package_size','barcode','notice_date_norm','source_url']
    missing=pd.DataFrame({'field':cols,'available':[int(main[c].ne('').sum()) for c in cols]});missing['missing']=len(main)-missing.available;missing['available_pct']=100*missing.available/len(main)
    write_csv(missing,m/'field_completeness.csv');bar(missing.set_index('field').available_pct.sort_values(ascending=False),f'Mức độ đầy đủ — {len(main)} dòng tập chính',f/'01_completeness.png','Tỷ lệ có giá trị (%)')
    for col,filename,title in [('recall_id','02_recall_events','Số dòng theo hồ sơ thu hồi'),('product_category','03_category','Phân bố nhóm sản phẩm'),('manufacturer','04_manufacturer','Nhà sản xuất theo dữ liệu công bố'),('recall_type','05_recall_type','Hình thức thu hồi'),('notice_month_norm','06_notice_month','Tháng thông báo'),('quality_flag','07_quality','Cờ chất lượng nguồn')]:
        counts=count_table(main[col],m/(col+'.csv'),col);bar(counts,title+' — tập chính',f/(filename+'.png'),top=12)
    count_table(main.recall_reason,m/'recall_reason.csv','recall_reason')
    scopes=count_table(pd.concat([main.recall_scope,supp.recall_scope]),m/'recall_scope.csv','recall_scope');bar(scopes,'Phạm vi thu hồi — hai bảng (dòng nguồn)',f/'08_scope.png')
    patterns=count_table(clean.batch_pattern,m/'batch_pattern_clean.csv','batch_pattern');bar(patterns,'Định dạng mã lô — tập đủ điều kiện sơ bộ',f/'09_batch_pattern.png')
    lengths=pd.to_numeric(clean.batch_length).value_counts().sort_index();write_csv(lengths.rename('count').rename_axis('length').reset_index(),m/'batch_length_clean.csv');bar(lengths,'Độ dài mã lô — tập đủ điều kiện sơ bộ',f/'10_batch_length.png')
    collision=clean.groupby('batch_key').agg(row_count=('record_id','size'),distinct_product_keys=('product_key','nunique'),products=('product_name',lambda x:' | '.join(sorted(set(x)))),record_ids=('record_id',lambda x:' | '.join(x))).reset_index().sort_values(['distinct_product_keys','row_count','batch_key'],ascending=[False,False,True]);write_csv(collision,m/'batch_collisions.csv');multi=collision[collision.distinct_product_keys>1];bar(multi.set_index('batch_key').distinct_product_keys,'Mã lô trùng giữa các tên sản phẩm — tập sơ bộ',f/'11_batch_collision.png','Số tên chuẩn hóa phân biệt',15)
    same=clean.groupby('product_key').agg(distinct_batches=('batch_key','nunique'),row_count=('record_id','size'),batches=('batch_key',lambda x:' | '.join(sorted(set(x))))).reset_index().sort_values('distinct_batches',ascending=False);write_csv(same,m/'product_multiple_batches.csv');bar(same[same.distinct_batches>1].set_index('product_key').distinct_batches,'Cùng tên sản phẩm có nhiều mã lô — tập sơ bộ',f/'12_multiple_batches.png','Số mã lô phân biệt',10)
    near=[]
    for product,g in clean.groupby('product_key'):
        for a,b in combinations(sorted(set(g.batch_key)),2):
            if edit_distance(a,b)==1:near.append({'product_key':product,'batch_a':a,'batch_b':b,'edit_distance':1,'record_ids_a':' | '.join(g.loc[g.batch_key==a,'record_id']),'record_ids_b':' | '.join(g.loc[g.batch_key==b,'record_id'])})
    write_csv(pd.DataFrame(near,columns=['product_key','batch_a','batch_b','edit_distance','record_ids_a','record_ids_b']),m/'near_batch_pairs_same_product.csv')
    global_near=[{'batch_a':a,'batch_b':b,'edit_distance':1} for a,b in combinations(sorted(set(clean.batch_key)),2) if abs(len(a)-len(b))<=1 and edit_distance(a,b)==1];write_csv(pd.DataFrame(global_near,columns=['batch_a','batch_b','edit_distance']),m/'near_batch_pairs_global.csv')
    both=clean[(clean.manufacture_date_norm!='')&(clean.expiry_date_norm!='')].copy();both['shelf_life_days']=(pd.to_datetime(both.expiry_date_norm)-pd.to_datetime(both.manufacture_date_norm)).dt.days
    write_csv(both[['record_id','manufacture_date_norm','expiry_date_norm','shelf_life_days']],m/'shelf_life_days.csv');hist(both.shelf_life_days,'Khoảng NSX–HSD theo hồ sơ — tập sơ bộ','Số ngày',f/'13_shelf_life.png')
    write_csv(review[['record_id','product_name','batch_number','quality_flag','preprocessing_review_reason','source_locator','verification_note']],m/'review_queue.csv')
    group=clean.groupby(['product_key','batch_key']).agg(rows=('record_id','size'),mfg_values=('manufacture_date_norm',lambda x:len(set(x)-{''})),exp_values=('expiry_date_norm',lambda x:len(set(x)-{''})),record_ids=('record_id',lambda x:' | '.join(x))).reset_index();group=group[group.rows>1];write_csv(group,m/'same_product_batch_review.csv')
    stats={'main_source_rows':len(main),'supplement_source_rows':len(supp),'clean_rows':len(clean),'review_rows':len(review),'source_eligible_rows':int(main.source_eligible.map(true).sum()),'main_recall_events':int(main.recall_id.nunique()),'clean_product_keys':int(clean.product_key.nunique()),'clean_batch_values':int(clean.batch_key.nunique()),'collision_batch_values':len(multi),'leading_zero_clean_rows':int(clean.leading_zero.map(true).sum()),'clean_multi_batch_product_keys':int((same.distinct_batches>1).sum()),'near_pairs_same_product':len(near),'near_pairs_global':len(global_near),'same_product_batch_groups_multiple_rows':len(group),'main_mfg_available':int(main.manufacture_date_norm.ne('').sum()),'main_expiry_available':int(main.expiry_date_norm.ne('').sum()),'main_notice_date_available':int(main.notice_date_norm.ne('').sum()),'vinpharma_source_rows':int(main.recall_id.eq('VN-2026-VINPHARMA').sum()),'top_collision':multi[['batch_key','distinct_product_keys','row_count']].head(5).to_dict('records')}
    # Numerical features describe records, never encode identifiers as numbers.
    features = clean[['record_id','product_category','batch_length']].copy()
    features['shelf_life_days'] = (pd.to_datetime(clean.expiry_date_norm, errors='coerce') - pd.to_datetime(clean.manufacture_date_norm, errors='coerce')).dt.days
    features['mfg_to_notice_days'] = (pd.to_datetime(clean.notice_date_norm, errors='coerce') - pd.to_datetime(clean.manufacture_date_norm, errors='coerce')).dt.days
    features['products_per_batch'] = clean.groupby('batch_key').product_key.transform('nunique')
    features['batches_per_product'] = clean.groupby('product_key').batch_key.transform('nunique')
    write_csv(features, m/'numeric_features.csv')
    numeric_analysis(features, ['batch_length','shelf_life_days','mfg_to_notice_days','products_per_batch','batches_per_product'], 'record_id', f, m, [('batch_length','products_per_batch'),('mfg_to_notice_days','shelf_life_days')])
    categorical_analysis(clean, 'product_category','batch_pattern',f,m)
    categorical_analysis(main, 'manufacturer','recall_type',f,m)
    grouped_boxplot(features,'product_category','shelf_life_days',f/'box_shelf_life_by_category.png')
    dump_json(stats,m/'summary.json');return stats

