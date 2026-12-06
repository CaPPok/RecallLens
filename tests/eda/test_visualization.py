from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
import pandas as pd
from src.eda.visualization import correlation_tables, iqr_flags, categorical_analysis, numeric_analysis


def test_pairwise_correlation():
    d=pd.DataFrame({'a':[1,2,3,4], 'b':[2,4,6,np.nan], 'constant':[1,1,1,1]})
    for method in ['pearson','spearman']:
        corr,n=correlation_tables(d,method)
        assert n.loc['a','b']==3
        assert np.isclose(corr.loc['a','b'],1)
        assert np.isnan(corr.loc['a','constant'])


def test_iqr_preserves_rows_and_ids():
    d=pd.DataFrame({'id':['01','02','03','04','05','06'],'x':[1,2,3,4,5,100], 'constant':[1]*6})
    bounds, flags=iqr_flags(d,['x','constant'],'id')
    assert flags['id'].tolist()==['06']
    assert len(d)==6
    assert bounds.loc[bounds.feature=='constant','status'].iloc[0]=='INSUFFICIENT_OR_ZERO_IQR'


def test_eda_outputs(tmp_path):
    f=tmp_path/'figures';m=tmp_path/'metrics';f.mkdir();m.mkdir()
    d=pd.DataFrame({'id':['01','02','03','04'],'x':[1,2,3,4],'y':[4,3,2,1],'a':['A','A','B','B'],'b':['X','X','Y','']})
    numeric_analysis(d,['x','y'],'id',f,m,[('x','y')])
    categorical_analysis(d,'a','b',f,m)
    assert (f/'correlation_pearson.png').is_file()
    assert (m/'correlation_spearman_pair_counts.csv').is_file()
    assert (m/'crosstab_a_vs_b.csv').is_file()
    assoc=pd.read_csv(m/'association_a_vs_b.csv')
    assert assoc.loc[0,'n_complete']==3
    assert np.isclose(assoc.loc[0,'cramers_v'],1)
