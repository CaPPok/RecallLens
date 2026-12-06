"""EDA tái lập từ dữ liệu đã tiền xử lý. Không có số liệu mô phỏng."""
from pathlib import Path
import json
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from src.utils.data_utils import write_csv

plt.rcParams.update({'font.family':'DejaVu Sans','figure.dpi':120,'axes.spines.top':False,'axes.spines.right':False})

def save_fig(fig,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);fig.tight_layout();fig.savefig(path,dpi=150,bbox_inches='tight');plt.close(fig)

def bar(series,title,path,xlabel='Số dòng',top=None):
    s=series.head(top) if top else series
    fig,ax=plt.subplots(figsize=(10,max(3,0.42*len(s)+1.5)))
    if len(s):
        s=s.iloc[::-1];bars=ax.barh([str(x) for x in s.index],s.values)
        ax.bar_label(bars,padding=3,fmt='%g');ax.margins(x=.15)
    else:ax.text(.5,.5,'Không có dữ liệu hợp lệ',transform=ax.transAxes,ha='center')
    ax.set(title=title,xlabel=xlabel);ax.grid(axis='x',alpha=.2);save_fig(fig,path)

def hist(s,title,xlabel,path,bins=20):
    s=pd.to_numeric(s,errors='coerce').dropna();fig,ax=plt.subplots(figsize=(8,4.3))
    if len(s):ax.hist(s,bins=bins);ax.axvline(s.median(),linestyle='--',label=f'Trung vị: {s.median():.2f}');ax.legend()
    else:ax.text(.5,.5,'Không có dữ liệu hợp lệ',transform=ax.transAxes,ha='center')
    ax.set(title=title,xlabel=xlabel,ylabel='Tần số');ax.grid(axis='y',alpha=.2);save_fig(fig,path)

def count_table(s,path,index_name):
    c=s.fillna('').replace('','(Thiếu)').value_counts();write_csv(c.rename('count').rename_axis(index_name).reset_index(),path);return c

def dump_json(obj,path):
    Path(path).parent.mkdir(parents=True,exist_ok=True);Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')


# Các biểu đồ bổ sung: đơn biến, hai biến và đa biến.
import numpy as np

def numeric_frame(df, columns):
    return df[columns].apply(pd.to_numeric, errors='coerce').replace([np.inf, -np.inf], np.nan)


def correlation_tables(numeric, method='pearson', min_pairs=3):
    """Pairwise complete observations; constant variables yield NA, never zero."""
    observed = numeric.notna().astype(int)
    pairs = observed.T @ observed
    corr = numeric.corr(method=method, min_periods=min_pairs)
    return corr, pairs


def heatmap(values, title, path, correlation=False):
    fig, ax = plt.subplots(figsize=(max(6, .85*len(values.columns)+2), max(4, .65*len(values)+2)))
    a = values.to_numpy(dtype=float)
    if not a.size or not np.isfinite(a).any():
        ax.text(.5,.5,'Không đủ dữ liệu',ha='center',transform=ax.transAxes)
        ax.set_axis_off()
    else:
        masked = np.ma.masked_invalid(a)
        opts = dict(cmap='coolwarm', vmin=-1, vmax=1) if correlation else dict(cmap='Blues', vmin=0)
        im = ax.imshow(masked, aspect='auto', **opts)
        fig.colorbar(im,ax=ax,shrink=.8)
        ax.set_xticks(range(len(values.columns)), labels=values.columns, rotation=40, ha='right')
        ax.set_yticks(range(len(values.index)), labels=values.index)
        for i in range(a.shape[0]):
            for j in range(a.shape[1]):
                if np.isfinite(a[i,j]):
                    ax.text(j,i,f'{a[i,j]:.2f}' if correlation else f'{a[i,j]:.0f}',ha='center',va='center',fontsize=8,
                            color='white' if (abs(a[i,j])>.65 if correlation else a[i,j]>.55*np.nanmax(a)) else 'black')
                else: ax.text(j,i,'NA',ha='center',va='center',fontsize=8)
    ax.set_title(title);save_fig(fig,path)


def iqr_flags(df, columns, id_col):
    """IQR flags are review candidates, not invalid data or deletion rules."""
    num = numeric_frame(df, columns); bounds=[]; flags=[]
    for col in columns:
        s=num[col].dropna(); n=len(s)
        q1,q3=s.quantile([.25,.75]) if n else (np.nan,np.nan)
        iqr=q3-q1; usable=n>=4 and iqr>0
        lo,hi=(q1-1.5*iqr,q3+1.5*iqr) if usable else (np.nan,np.nan)
        mask=(num[col]<lo)|(num[col]>hi) if usable else pd.Series(False,index=num.index)
        bounds.append(dict(feature=col,n=n,q1=q1,q3=q3,iqr=iqr,lower=lo,upper=hi,flagged=int(mask.sum()),status='OK' if usable else 'INSUFFICIENT_OR_ZERO_IQR'))
        for idx in num.index[mask]:
            flags.append({id_col:df.loc[idx,id_col],'feature':col,'value':num.loc[idx,col],'lower':lo,'upper':hi})
    return pd.DataFrame(bounds),pd.DataFrame(flags,columns=[id_col,'feature','value','lower','upper'])


def numeric_analysis(df, columns, id_col, f, m, scatter_pairs):
    n=numeric_frame(df,columns)
    desc=n.describe().T.rename_axis('feature').reset_index()
    desc['missing']=len(n)-desc['count'];write_csv(desc,m/'descriptive_numeric.csv')
    for method in ['pearson','spearman']:
        corr,pairs=correlation_tables(n,method)
        write_csv(corr.rename_axis('feature').reset_index(),m/f'correlation_{method}.csv')
        write_csv(pairs.rename_axis('feature').reset_index(),m/f'correlation_{method}_pair_counts.csv')
        heatmap(corr,f'Tương quan {method.title()} (NA: không xác định)',f/f'correlation_{method}.png',True)
    bounds,flags=iqr_flags(df,columns,id_col)
    write_csv(bounds,m/'iqr_bounds.csv');write_csv(flags,m/'iqr_candidates.csv')
    fig,axes=plt.subplots((len(columns)+2)//3,3,figsize=(12,3.3*((len(columns)+2)//3)),squeeze=False)
    for ax,col in zip(axes.flat,columns):
        s=n[col].dropna()
        if len(s):ax.boxplot(s.to_numpy(),vert=True)
        else:ax.text(.5,.5,'NA',transform=ax.transAxes,ha='center')
        ax.set_title(col);ax.set_xticks([]);ax.grid(axis='y',alpha=.2)
    for ax in list(axes.flat)[len(columns):]:ax.set_visible(False)
    fig.suptitle('Phân bố số và ứng viên ngoại lệ IQR');save_fig(fig,f/'numeric_boxplots.png')
    scatter_stats=[]
    for x,y in scatter_pairs:
        pair=n[[x,y]].dropna();fig,ax=plt.subplots(figsize=(7.5,4.8));ax.scatter(pair[x],pair[y],alpha=.45,s=20)
        r=pair[x].corr(pair[y]) if len(pair)>=3 and pair[x].nunique()>1 and pair[y].nunique()>1 else np.nan
        ax.set(xlabel=x,ylabel=y,title=f'{x} / {y} — n={len(pair)}' + (f', Pearson r={r:.2f}' if pd.notna(r) else ', r=NA'));ax.grid(alpha=.2)
        save_fig(fig,f/f'scatter_{x}_{y}.png');scatter_stats.append(dict(x=x,y=y,n=len(pair),pearson_r=r))
    write_csv(pd.DataFrame(scatter_stats),m/'scatter_pair_stats.csv')


def categorical_analysis(df, a, b, f, m, top=10):
    """Crosstab full data. Plot top categories + Other; descriptive Cramér V only."""
    x=df[a].fillna('').replace('','(Thiếu)'); y=df[b].fillna('').replace('','(Thiếu)')
    counts=pd.crosstab(x,y); stem=f'{a}_vs_{b}'
    write_csv(counts.rename_axis(a).reset_index(),m/f'crosstab_{stem}.csv')
    pct=counts.div(counts.sum(axis=1),axis=0)*100
    write_csv(pct.rename_axis(a).reset_index(),m/f'crosstab_{stem}_row_pct.csv')
    # Exclude missing from association estimate; no p-value or population inference.
    observed=pd.crosstab(x[(x!='(Thiếu)')&(y!='(Thiếu)')],y[(x!='(Thiếu)')&(y!='(Thiếu)')]).to_numpy(dtype=float)
    total=observed.sum();nr,nc=observed.shape; v=np.nan; sparse=np.nan
    if total and min(nr,nc)>1:
        expected=np.outer(observed.sum(axis=1),observed.sum(axis=0))/total
        chi2=np.sum((observed-expected)**2/expected)
        v=float(np.sqrt(chi2/(total*min(nr-1,nc-1))))
        sparse=float((expected<5).mean())
    write_csv(pd.DataFrame([dict(variable_a=a,variable_b=b,n_complete=int(total),cramers_v=v,expected_lt5_fraction=sparse,interpretation='DESCRIPTIVE_ONLY')]),m/f'association_{stem}.csv')
    def collapse(s):
        keep=s.value_counts().head(top).index
        return s.where(s.isin(keep),'(Nhóm khác)')
    plot=pd.crosstab(collapse(x),collapse(y));heatmap(plot,f'{a} × {b} — số dòng',f/f'crosstab_{stem}.png')
    if not plot.empty:
        fig,ax=plt.subplots(figsize=(10,max(4,len(plot)*.55+1)))
        plot.div(plot.sum(axis=1),axis=0).mul(100).plot.barh(stacked=True,ax=ax)
        ax.set(xlabel='Tỷ lệ trong nhóm (%)',ylabel=a,title=f'{a} × {b} — cơ cấu trong nhóm');ax.legend(title=b,bbox_to_anchor=(1.02,1),loc='upper left',fontsize=8)
        save_fig(fig,f/f'stacked_{stem}.png')


def grouped_boxplot(df, group, value, path, max_groups=8):
    work=df[[group,value]].copy();work[value]=pd.to_numeric(work[value],errors='coerce');work=work.dropna();work=work[work[group]!='']
    groups=work[group].value_counts().head(max_groups).index
    fig,ax=plt.subplots(figsize=(9,max(4,len(groups)*.55+1)))
    if len(groups):
        ax.boxplot(
            [work.loc[work[group] == g, value].to_numpy() for g in groups],
            orientation="horizontal",
            tick_labels=[
                f"{g} (n={(work[group] == g).sum()})"
                for g in groups
            ]
        )
        ax.grid(axis="x", alpha=0.2)
    else:ax.text(.5,.5,'Không đủ dữ liệu',ha='center',transform=ax.transAxes)
    ax.set(title=f'{value} theo {group}',xlabel=value);save_fig(fig,path)
