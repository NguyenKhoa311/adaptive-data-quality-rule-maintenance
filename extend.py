"""Secondary analysis. Preserve all primary runs and never select on February."""
from pathlib import Path
import csv, json, hashlib, statistics, math
from collections import Counter
from benchmark import build, score, N, SEED
from profile import sql, rules, limit99, save, verify, duckdb

cfg=json.loads(Path('extension.json').read_text())
out=Path('experiment_logs/extension')
out.mkdir(parents=True,exist_ok=True)
val=cfg['validation_month']
test=cfg['evaluation_month']
methods=['Static','Refit','Contract']

def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def verify_primary():
    verify()
    assert duckdb.__version__=='1.3.2' and N==cfg['rows_per_group']
    assert SEED+3==cfg['main_seed'] and (val,test)==('2025-01','2025-02')
    for line in Path('experiment_logs/replay.sha256').read_text().splitlines():
        expected,path=line.split()
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected,path

def gate(q):
    boundary=read('experiment_logs/boundary_tests.csv')
    assert len(boundary)==len({(x['at'],x['code']) for x in boundary})==39
    variants={
      'Static':rules(q),
      'SIM01':rules(q,True),
      'R7wide':rules(cfg['r7_probe_miles']),
      'R2retro':{**rules(q),'R2':'payment_type IS NULL OR payment_type NOT BETWEEN 0 AND 7'},
      'R2wide':{**rules(q),'R2':rules(q,True)['R2'].replace('payment_type=7','payment_type BETWEEN 7 AND 9')}}
    results=[]; tests=[]; details=[]
    for name,checks in variants.items():
        changed=[k for k in checks if checks[k]!=variants['Static'][k]]
        assert len(changed)==int(name!='Static')
        n=failed=0
        if 'R2' in changed:
            for row in boundary:
                p=row['code'] or 'NULL'
                t="TIMESTAMP '"+row['at']+"'" if row['at'] else 'NULL::TIMESTAMP'
                hit=sql(f"""select {checks['R2']} from
                     (select {p}::bigint payment_type, {t} tpep_pickup_datetime)""").fetchone()[0]
                ok=hit==(row['expected_alert']=='True')
                n+=1
                failed+=int(not ok)
                tests.append(dict(candidate=name,at=row['at'],code=row['code'],
                                  expected_alert=row['expected_alert'],candidate_alert=hit,passed=ok))
        limit=cfg['r7_probe_miles'] if 'R7' in changed else q
        block=score(val,'validation',f'data/test/{val}.csv',name,limit,
                    predicates=checks,log_dir=out)
        details.extend(block)
        r=next(x for x in block if x['scenario']=='ALL')
        if name=='Static': ref=r
        reasons=[]
        if r['FP']>=ref['FP']: reasons.append('FP did not fall')
        if r['FN']>ref['FN']: reasons.append('FN increased')
        if failed: reasons.append('R2 boundary violations')
        outcome='REFERENCE' if not changed else 'REJECT' if reasons else 'ACCEPT'
        results.append(dict(**r,changed_rule=''.join(changed),
            delta_FP=r['FP']-ref['FP'],delta_FN=r['FN']-ref['FN'],
            boundary_n=n,boundary_failed=failed,decision=outcome,
            reason=' | '.join(reasons) if changed else 'reference',
            predicate_sql=checks[changed[0]] if changed else ''))
    save('results/safety_gate.csv',results)
    save(out/'gate_groups.csv',details)
    save(out/'gate_boundary.csv',tests)

def scenarios():
    rows=[]
    for method in methods:
        logs=read(f'experiment_logs/{test}_{method}.csv')
        for sid in ['C','B1','B2','H1','H2','H3','H4','U']:
            group=[r for r in logs if r['scenario']==sid]
            assert len(group)==N and len(set(r['label'] for r in group))==1
            label=group[0]['label']
            alerts=sum(bool(x['hits']) for x in group)
            d=dict(TP=None,FP=None,FN=None,TN=None)
            if label!='':
                d=dict(TP=alerts if label=='1' else 0,FP=alerts if label=='0' else 0,
                       FN=N-alerts if label=='1' else 0,TN=N-alerts if label=='0' else 0)
            rows.append(dict(month=test,method=method,scenario=sid,n=N,label=label,
                        alerts=alerts,no_alert=N-alerts,scored=label!='',**d))
    save('results/scenario_holdout.csv',rows)

def seeds(q):
    prior=limit99(cfg['refit_p99_source'])
    baseline=[r for r in read('results/baseline_results.csv') if r['month']==test]
    scores=[dict(seed=cfg['main_seed'],**r) for r in baseline]
    for seed in cfg['extra_seeds']:
        folder=out/str(seed)
        folder.mkdir(exist_ok=True)
        plan=[]
        path=build(test,3,'holdout',plan,seed=seed,out_dir=folder)
        save(folder/'scenarios.csv',plan)
        for name in methods:
            block=score(test,'holdout',path,name,prior if name=='Refit' else q,log_dir=folder)
            scores.extend(dict(seed=seed,**x) for x in block if x['scenario']=='ALL')
    save('results/seed_results.csv',scores)
    summary=[]
    for name in methods:
        for metric in ['Precision','Recall','FPR','F1']:
            values=[100*float(x[metric]) for x in scores if x['method']==name]
            summary.append(dict(method=name,metric=metric,n_seeds=len(values),mean_pct=statistics.mean(values),
                         sd_pp=statistics.stdev(values),min_pct=min(values),max_pct=max(values)))
    save('results/seed_summary.csv',summary)

if __name__=='__main__':
    verify_primary()
    q=limit99(cfg['static_p99_source'])
    gate(q)
    scenarios()
    seeds(q)
