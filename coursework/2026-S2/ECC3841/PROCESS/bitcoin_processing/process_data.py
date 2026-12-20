"""Build strictly lagged rating features. Python 3, pandas, numpy.
Usage: python process_data.py path/to/raw.csv [output_directory]
The raw input must contain four headerless columns and unique directed pairs.
"""
from pathlib import Path
from collections import defaultdict
import sys, hashlib, json
import numpy as np
import pandas as pd

def main(src, dest):
    dest.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(src, header=None, names=['source','target','rating','timestamp'])
    for c in d: d[c] = pd.to_numeric(d[c], errors='raise')
    assert not d.isna().any().any(), 'Missing input values'
    assert np.isfinite(d.to_numpy()).all(), 'Nonfinite input'
    for c in ['source','target','rating']:
        assert (d[c] == np.floor(d[c])).all(), 'Noninteger IDs or rating'
        d[c] = d[c].astype('int64')
    assert d.rating.between(-10,10).all()
    assert not (d.source == d.target).any(), 'Self-ratings require review'
    assert not d.duplicated(['source','target']).any(), 'Repeated pairs require a history policy'
    d['input_row'] = np.arange(1,len(d)+1)
    d = d.sort_values(['timestamp','input_row'],kind='stable').reset_index(drop=True)
    d['event_id'] = np.arange(1,len(d)+1)
    d['date_utc'] = pd.to_datetime(d.timestamp,unit='s',utc=True).dt.strftime('%Y-%m-%d %H:%M:%S')
    d['month'] = d.date_utc.str[:7]
    incoming, outgoing = defaultdict(dict), defaultdict(dict)
    values=[]
    for _, group in d.groupby('timestamp', sort=False):
        for r in group.itertuples(index=False):
            prior = incoming[r.target]
            given = outgoing[r.source]
            local = [v for k,v in prior.items() if given.get(k,0)>0]
            outside = [v for k,v in prior.items() if given.get(k,0)<=0]
            lm = np.mean(local) if local else np.nan
            om = np.mean(outside) if outside else np.nan
            rev = outgoing[r.target].get(r.source)
            weights = [(given[k],v) for k,v in prior.items() if given.get(k,0)>0]
            wmean = sum(w*v for w,v in weights)/sum(w for w,v in weights) if weights else np.nan
            values.append(dict(local_mean=lm,outside_mean=om,disagreement=lm-om,
                n_local=len(local),n_outside=len(outside),prior_in_count=len(prior),
                prior_out_count=len(given),prior_neg_share=np.mean(np.array(list(prior.values()))<0) if prior else np.nan,
                prior_given_mean=np.mean(list(given.values())) if given else np.nan,
                reverse_exists=int(rev is not None),reverse_rating=rev if rev is not None else 0,
                local_weighted_mean=wmean,weighted_disagreement=wmean-om))
        for r in group.itertuples(index=False):
            incoming[r.target][r.source]=r.rating
            outgoing[r.source][r.target]=r.rating
    out = pd.concat([d,pd.DataFrame(values)],axis=1)
    out['negative']=(out.rating<0).astype(int)
    out['main_sample']=((out.n_local>0)&(out.n_outside>0)).astype(int)
    main=out[out.main_sample==1].copy()
    assert (out.n_local+out.n_outside==out.prior_in_count).all()
    assert out.loc[out.n_local==0,'local_mean'].isna().all()
    assert out.loc[out.n_outside==0,'outside_mean'].isna().all()
    assert main[['local_mean','outside_mean','disagreement','prior_neg_share']].notna().all().all()
    # Independent raw-history reconstruction checks, including early/late/random events.
    rng=np.random.default_rng(3400)
    checks=np.unique(np.r_[0,len(d)-1,rng.choice(len(d),min(100,len(d)),replace=False)])
    for idx in checks:
        e=out.iloc[idx]; h=d[d.timestamp<e.timestamp]
        trusted=set(h.loc[(h.source==e.source)&(h.rating>0),'target'])
        p=h[h.target==e.target]; loc=p[p.source.isin(trusted)].rating; oth=p[~p.source.isin(trusted)].rating
        assert len(loc)==e.n_local and len(oth)==e.n_outside
        for actual, expected in [(e.local_mean,loc.mean()),(e.outside_mean,oth.mean())]:
            assert (pd.isna(actual) and pd.isna(expected)) or np.isclose(actual,expected)
        reverse=h[(h.source==e.target)&(h.target==e.source)]
        assert e.reverse_exists==int(len(reverse)>0)
        assert e.reverse_rating==(reverse.rating.iloc[0] if len(reverse) else 0)
    out.to_csv(dest/'bitcoin_all_processed.csv',index=False,encoding='utf-8-sig',na_rep='')
    main.to_csv(dest/'bitcoin_main_sample.csv',index=False,encoding='utf-8-sig',na_rep='')
    flow=pd.DataFrame({'stage':['All ratings','Target has prior ratings','Has local source','Has local and outside sources','Main sample without prior reverse rating'],
        'n':[len(out),int((out.prior_in_count>0).sum()),int((out.n_local>0).sum()),len(main),int((main.reverse_exists==0).sum())]})
    flow.to_csv(dest/'sample_flow.csv',index=False,encoding='utf-8-sig')
    main.select_dtypes('number').describe().T.to_csv(dest/'descriptive_statistics.csv',encoding='utf-8-sig')
    metrics=dict(input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),rows=len(out),nodes=len(set(d.source)|set(d.target)),main_rows=len(main),
        main_raters=main.source.nunique(),main_targets=main.target.nunique(),disagreement_share=float((main.disagreement.abs()>1e-8).mean()),
        main_negative_share=float(main.negative.mean()),same_timestamp_extra_rows=int(d.timestamp.duplicated().sum()),
        independent_history_checks=len(checks),date_start=d.date_utc.iloc[0],date_end=d.date_utc.iloc[-1],
        regression_status='Not estimated; R script supplied separately')
    (dest/'validation.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(metrics,ensure_ascii=False,indent=2)); print(flow.to_string(index=False))

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).parent)
