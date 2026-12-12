"""Secondary stress tests on frozen February predictions, using standard Python."""
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from datetime import date

os.chdir(Path(__file__).resolve().parent)
cfg=json.loads(Path('extension.json').read_text())
log=Path('experiment_logs')
methods=['Static','Refit','Contract']
# For each allocation, give E1-E4 equal shares. Last condition replaces 336 B1 with C.
allocations={'P01':(528,528,528,4),'P10':(480,480,480,40),
             'P40':(320,320,320,160),'P10_low_B1':(816,144,480,40)}

def read(path):
    with open(path,encoding='utf-8-sig',newline='') as src:
        return list(csv.DictReader(src))

def save(path,rows):
    with open(path,'w',encoding='utf-8-sig',newline='') as dest:
        w=csv.DictWriter(dest,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

def choose(observation,as_of,sources):
    active={value for value,start in sources if value and start and date.fromisoformat(start)<=date.fromisoformat(as_of)}
    if len(active)!=1:
        return 'REVIEW'
    if observation=='compatible_fee_column' or 'deny' in active:
        return 'KEEP'
    return 'REVISE'

def actions():
    results=[]
    for case in read('evidence/action_cases.csv'):
        docs=[(case['source_'+i],case['effective_'+i]) for i in 'ab']
        result=choose(case['observation'],case['as_of'],docs)
        results.append(dict(**case,predicted=result,match=result==case['expected']))
    save('results/action_checks.csv',results)

def boundaries():
    cases=read(log/'extension/gate_boundary.csv')
    labels={'0-6':list(map(str,range(7))),'7':['7'],'8':['8'],'9':['9'],'NULL, -1, 99':['','-1','99']}
    times=['2024-12-31 23:59:59','2025-01-01 00:00:00','']
    summary=[]
    for name,codes in labels.items():
        group=[r for r in cases if r['code'] in codes]
        res=dict(codes=name,n=len(codes)*3)
        for col,t in zip(['before','effective','missing_time'],times):
            targets={r['expected_alert'] for r in group if r['at']==t}
            assert len(targets)==1
            res[col]='alert' if targets=={'True'} else 'pass'
        for cand in ['SIM01','R2retro','R2wide']:
            block=[x for x in group if x['candidate']==cand]
            assert len(block)==res['n']
            res[cand+'_failed']=sum(x['passed']=='False' for x in block)
        summary.append(res)
    assert sum(x['n'] for x in summary)==39
    save('results/boundary_groups.csv',summary)

def samples():
    results=[]; selected=[]
    for seed in [cfg['main_seed'],*cfg['extra_seeds']]:
        folder=log if seed==cfg['main_seed'] else log/'extension'/str(seed)
        predictions={name:{x['case_id']:x for x in read(folder/f'2025-02_{name}.csv')} for name in methods}
        groups=defaultdict(list)
        for key,r in predictions['Static'].items():
            if r['label']!='':
                groups[r['scenario']].append(key)
        assert set(groups)=={'C','B1','B2','E1','E2','E3','E4'}
        for keys in groups.values():
            keys.sort(key=lambda k:hashlib.sha256(f'{seed}|{k}'.encode()).digest())
        for arm,(c,b1,b2,e) in allocations.items():
            quotas={'C':c,'B1':b1,'B2':b2,**{f'E{i}':e for i in range(1,5)}}
            ids=[k for sid,n in quotas.items() for k in groups[sid][:n]]
            assert len(ids)==len(set(ids))==1600
            selected.extend(dict(seed=seed,arm=arm,case_id=k,scenario=predictions['Static'][k]['scenario']) for k in ids)
            for name in methods:
                rows=[predictions[name][k] for k in ids]
                assert all(x['label']==('1' if x['scenario'].startswith('E') else '0') for x in rows)
                counts=Counter((r['label'],bool(r['hits'])) for r in rows)
                tp,fp,fn,tn=[counts[v] for v in [('1',True),('0',True),('1',False),('0',False)]]
                assert tp+fn==4*e and fp+tn==c+b1+b2
                results.append(dict(seed=seed,arm=arm,method=name,n=len(ids),errors=4*e,C=c,B1=b1,B2=b2,per_error=e,
                   TP=tp,FP=fp,FN=fn,TN=tn,Precision=tp/(tp+fp),Recall=tp/(tp+fn),FPR=fp/(fp+tn),F1=2*tp/(2*tp+fp+fn)))
    save(log/'sensitivity_ids.csv',selected)
    save('results/sensitivity.csv',results)
    summary=[]
    for arm in allocations:
        for m in methods:
            block=[r for r in results if r['arm']==arm and r['method']==m]
            assert len(block)==5
            avg={k+'_pct':mean(x[k] for x in block)*100 for k in ('Precision','Recall','FPR','F1')}
            summary.append(dict(arm=arm,method=m,seeds=len(block),**avg))
    save('results/sensitivity_summary.csv',summary)

if __name__=='__main__':
    actions()
    boundaries()
    samples()
