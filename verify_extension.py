"""Recalculate revised rule hits and decisions without DuckDB or benchmark code."""
import csv, json, math, os
from pathlib import Path
from collections import Counter
os.chdir(Path(__file__).resolve().parent)
cfg=json.loads(Path('extension.json').read_text())
root=Path('experiment_logs/extension')
def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def verify(row,folder,path,name):
    data=read(path)
    logs=read(folder/(row['month']+'_'+name+'.csv'))
    log={x['case_id']:x for x in logs}
    assert len(data)==len(log)==len(logs)==len(set(x['case_id'] for x in data))==8000
    counts=Counter()
    for r in data:
        actual=log[r['case_id']]
        code=int(r['payment_type'])
        distance=float(r['trip_distance'])
        after=r['tpep_pickup_datetime']>='2025-01-01'
        valid=code in range(7)
        if name=='R2retro': valid|=code==7
        if name=='R2wide': valid|=after and 7<=code<=9
        if name in ('Contract','SIM01'): valid|=after and code==7
        lim={'Refit':19.5,'R7wide':50}.get(name,19.9)
        assert float(row['threshold_miles'])==lim
        flags=[not valid,not math.isfinite(distance) or distance<0,int(r['passenger_count'])<0,
              r['store_and_fwd_flag'] not in ('Y','N'),r['tpep_dropoff_datetime']<r['tpep_pickup_datetime'],distance>lim]
        assert actual['hits']=='|'.join(f'R{i}' for i,v in enumerate(flags,2) if v)
        assert actual['label']==r['label'] and actual['scenario']==r['scenario']
        if r['scenario']=='U':
            assert not r['label']
            continue
        pred=any(flags)
        counts[('T' if pred==(r['label']=='1') else 'F')+('P' if pred else 'N')]+=1
    tp,fp,fn,tn=[counts[k] for k in ('TP','FP','FN','TN')]
    assert tp+fn==4000 and fp+tn==3000
    assert all(int(row[k])==counts[k] for k in ('TP','FP','FN','TN'))
    for k,v in dict(Precision=tp/(tp+fp),Recall=tp/4000,FPR=fp/3000,F1=2*tp/(2*tp+fp+fn)).items():
        assert math.isclose(float(row[k]),v)
rows=read('results/seed_results.csv')
assert len(rows)==15
for r in rows:
    seed=int(r['seed'])
    main=seed==cfg['main_seed']
    folder=Path('experiment_logs') if main else root/str(seed)
    verify(r,folder,'data/test/2025-02.csv' if main else folder/'2025-02.csv',r['method'])
for seed in [cfg['main_seed'],*cfg['extra_seeds']]:
    block={x['method']:x for x in rows if int(x['seed'])==seed}
    assert len(block)==3
    a,b=block['Static'],block['Contract']
    assert int(a['FP'])-int(b['FP'])==1000 and a['FN']==b['FN']
    if seed==cfg['main_seed']:
        for name,metrics in block.items():
            scenarios=[r for r in read('results/scenario_holdout.csv') if r['method']==name]
            assert len(scenarios)==8
            assert all(sum(int(x[k] or 0) for x in scenarios)==int(metrics[k]) for k in ('TP','FP','FN','TN'))
            u=next(x for x in scenarios if x['scenario']=='U')
            assert u['alerts']=='1000' and u['label']=='' and u['scored']=='False'
print('PASS: 5 seeds x 3 methods, scenario counts and U exclusions')
candidates=read('results/safety_gate.csv')
assert len(candidates)==5
for r in candidates:
    name=r['method']
    verify(r,root,'data/test/2025-01.csv',name)
    tests=[t for t in read(root/'gate_boundary.csv') if t['candidate']==name]
    assert len(tests)==(39 if r['changed_rule']=='R2' else 0)
    for t in tests:
        code=int(t['code']) if t['code'] else None
        after=t['at']>='2025-01-01'
        old=code in range(7)
        valid=old or (after and code==7)
        actual=old or {'SIM01':(after and code==7),'R2retro':code==7,'R2wide':after and code in (7,8,9)}[name]
        assert str(not valid)==t['expected_alert'] and str(not actual)==t['candidate_alert']
        assert str(valid==actual)==t['passed']
    assert sum(x['passed']=='False' for x in tests)==int(r['boundary_failed'])
    assert r['decision']=={'Static':'REFERENCE','SIM01':'ACCEPT'}.get(name,'REJECT')
print('PASS: validation baseline and 4 candidates, 117 R2 checks, 3 unsafe candidates rejected')
