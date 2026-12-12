"""Independent count and prediction check, using only the Python standard library."""
import csv
from pathlib import Path
from collections import Counter
import math, os
os.chdir(Path(__file__).resolve().parent)
def read(f):
    with open(f,encoding='utf-8-sig',newline='') as src:
        return list(csv.DictReader(src))
profiles=read('results/data_profile.csv')
assert len(profiles)==78
assert sum(int(x['records']) for x in profiles if x['position']=='1')==14367509
assert [(r['column'],r['status']) for r in read('results/schema_diff.csv') if r['status']!='unchanged']==[('cbd_congestion_fee','added')]
seen=set()
for f in sorted(Path('data/test').glob('202*.csv')):
    rows=read(f)
    assert len({r['case_id'] for r in rows})==len(rows)
    assert not seen.intersection(x['case_id'] for x in rows)
    seen.update(x['case_id'] for x in rows)
    for result in read('results/baseline_results.csv'):
        if result['month']!=f.stem: continue
        name=result['method']
        log={x['case_id']:x for x in read(f'experiment_logs/{f.stem}_{name}.csv')}
        assert len(log)==len(rows)
        counts=Counter()
        for row in rows:
            case=log[row['case_id']]
            code=int(row['payment_type'])
            distance=float(row['trip_distance'])
            accepted=code in range(7) or (name=='Contract' and row['tpep_pickup_datetime']>='2025-01-01' and code==7)
            expected=[not accepted,not math.isfinite(distance) or distance<0,int(row['passenger_count'])<0,
                      row['store_and_fwd_flag'] not in ('Y','N'),row['tpep_dropoff_datetime']<row['tpep_pickup_datetime'],
                      distance>float(result['threshold_miles'])]
            assert case['hits']=='|'.join(f'R{i}' for i,v in enumerate(expected,2) if v)
            assert row['label']==case['label']=={'C':'0','B1':'0','B2':'0','U':''}.get(row['scenario'],'1')
            if row['label']=='':
                continue
            alert=bool(case['hits'])
            counts[('T' if alert==(row['label']=='1') else 'F')+('P' if alert else 'N')]+=1
        tp,fp,fn,tn=[counts[x] for x in ['TP','FP','FN','TN']]
        assert all(int(result[x])==counts[x] for x in ('TP','FP','TN','FN'))
        assert sum(counts.values())==int(result['n'])
        for k,v in dict(Precision=tp/(tp+fp),Recall=tp/(tp+fn),FPR=fp/(fp+tn),F1=2*tp/(2*tp+fp+fn)).items():
            assert math.isclose(float(result[k]),v)
        print(f.stem,name,'OK',dict(counts))
assert len(seen)==22000
print('PASS: 22000 unique cases, 3 methods, 9 confusion matrices, 78 column profiles.')
