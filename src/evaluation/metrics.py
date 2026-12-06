"""Selective classification metrics; abstentions excluded from conditional denominators only."""
from src.utils.data_utils import edit_distance, name_key, text

def ratio(a,b):return a/b if b else None

def classification(rows):
    tp=fp=tn=fn=ap=an=0
    for r in rows:
        y=int(r['truth']);s=r['status']
        if y not in (0,1):raise ValueError(y)
        if s=='MATCHED':tp+=y;fp+=1-y
        elif s=='NOT_MATCHED':fn+=y;tn+=1-y
        elif s=='UNCERTAIN':ap+=y;an+=1-y
        else:raise ValueError(s)
    n=tp+fp+tn+fn+ap+an;dec=tp+fp+tn+fn
    return dict(n=n,tp=tp,fp=fp,tn=tn,fn=fn,abstained_positive=ap,abstained_negative=an,coverage=ratio(dec,n),abstention_rate=ratio(ap+an,n),precision=ratio(tp,tp+fp),recall_decided=ratio(tp,tp+fn),f1_decided=ratio(2*tp,2*tp+fp+fn),fpr_decided=ratio(fp,fp+tn),fnr_decided=ratio(fn,fn+tp),recall_all_positive=ratio(tp,tp+fn+ap),missed_or_unconfirmed_positive_rate=ratio(fn+ap,tp+fn+ap),false_alert_rate_all_negative=ratio(fp,fp+tn+an),correct_decision_rate_all=ratio(tp+tn,n),accuracy_decided=ratio(tp+tn,dec))

def field_metrics(pairs,normalizer=text):
    pairs=[(normalizer(g),normalizer(p)) for g,p in pairs if normalizer(g)]
    n=len(pairs);present=sum(bool(p) for g,p in pairs);exact=sum(g==p for g,p in pairs)
    return dict(n=n,predicted=present,coverage=ratio(present,n),exact_accuracy=ratio(exact,n),exact_accuracy_when_predicted=ratio(exact,present),cer=ratio(sum(edit_distance(g,p) for g,p in pairs),sum(len(g) for g,p in pairs)))
