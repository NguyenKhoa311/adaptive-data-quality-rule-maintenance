"""Check controlled labels, subsample counts, source IDs and policy outputs."""
import csv, os, math, statistics
from pathlib import Path
from datetime import datetime
from collections import Counter,defaultdict
os.chdir(Path(__file__).resolve().parent)
def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
for path in [*Path('data/test').glob('*.csv'),*Path('experiment_logs/extension').glob('*/2025-02.csv')]:
    for row in read(path):
        sid=row['scenario']
        assert row['label']=={'C':'0','B1':'0','B2':'0','E1':'1','E2':'1','E3':'1','E4':'1','U':''}[sid]
        n=float(row['trip_distance'])
        d=float(row['original_trip_distance'])
        elapsed=(datetime.fromisoformat(row['tpep_dropoff_datetime'])-datetime.fromisoformat(row['tpep_pickup_datetime'])).total_seconds()
        if sid=='B2':
            lo=16 if row['month']=='2025-02' else 15
            assert lo<=n<=lo+10 and elapsed==round(n*120)
        if sid=='E4': assert math.isclose(n,d*{'2024-12':2,'2025-01':10,'2025-02':5}[row['month']])
        if sid=='E3': assert elapsed<0
        if sid=='E2': assert n==-d
        if sid=='E1': assert row['payment_type'] in ('-1','9','99')
        if sid=='B1': assert row['payment_type']=='7'
groups=read('results/boundary_groups.csv')
assert sum(int(g['n']) for g in groups)==39
assert [sum(int(g[k+'_failed']) for g in groups) for k in ['SIM01','R2retro','R2wide']]==[0,2,2]
act=read('results/action_checks.csv')
assert len(act)==8 and all(x['predicted']==x['expected'] for x in act)
assert Counter(x['predicted'] for x in act)=={'KEEP':2,'REVISE':2,'REVIEW':4}
sel=defaultdict(dict)
for row in read('experiment_logs/sensitivity_ids.csv'):
    sel[row['seed'],row['arm']][row['case_id']]=row['scenario']
assert len(sel)==20 and all(len(x)==1600 for x in sel.values())
scores=read('results/sensitivity.csv')
assert len(scores)==60
for (seed,arm),ids in sel.items():
    block={r['method']:r for r in scores if (r['seed'],r['arm'])==(seed,arm)}
    assert len(block)==3
    base=Path('experiment_logs')
    if seed!='20261215': base=base/'extension'/seed
    for method,r in block.items():
        data=[a for a in read(base/f'2025-02_{method}.csv') if a['case_id'] in ids]
        assert len(data)==1600 and all(a['scenario']==ids[a['case_id']] and a['label'] for a in data)
        errors=sum(int(a['label']) for a in data)
        assert errors=={'P01':16,'P10':160,'P40':640,'P10_low_B1':160}[arm]
        tp=sum(int(a['label']) for a in data if a['hits'])
        fp=sum(bool(a['hits']) for a in data)-tp
        for key,expected in dict(TP=tp,FP=fp,FN=errors-tp,TN=1600-errors-fp,Precision=tp/(tp+fp),
          Recall=tp/errors,FPR=fp/(1600-errors),F1=2*tp/(tp+fp+errors)).items():
            assert math.isclose(float(r[key]),expected)
    assert math.isclose(float(block['Static']['FPR'])-float(block['Contract']['FPR']),.1 if arm=='P10_low_B1' else 1/3)
    if arm=='P10_low_B1':
        old=sel[seed,'P10']
        assert Counter(v for k,v in ids.items() if k not in old)=={'C':336}
        assert Counter(v for k,v in old.items() if k not in ids)=={'B1':336}
for row in read('results/sensitivity_summary.csv'):
    for k in ['Precision','FPR','Recall','F1']:
        vals=[float(r[k])*100 for r in scores if (r['arm'],r['method'])==(row['arm'],row['method'])]
        assert len(vals)==5 and math.isclose(statistics.mean(vals),float(row[k+'_pct']))
for s in read('results/seed_summary.csv'):
    vals=[float(r[s['metric']])*100 for r in read('results/seed_results.csv') if r['method']==s['method']]
    assert len(vals)==5 and math.isclose(statistics.stdev(vals),float(s['sd_pp']))
print('PASS: labels, 39 grouped cases, 8 policy decisions, 20 subsamples, 60 score rows and seed variation')
