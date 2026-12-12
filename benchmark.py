"""Controlled, deterministic benchmark. Run after profile.py."""
from profile import months, paths, verify, limit99, sql, rules, save, Path, json, sys, duckdb
from datetime import timedelta
from random import Random
from collections import Counter

SEED=20261212
N=1000
design=[
    ('C','control',0,'KEEP','Giữ nguyên phần chiếu của dòng tham chiếu'),
    ('B1','benign',0,'REVISE R2','payment_type = 7 theo SIM-01'),
    ('B2','benign',0,'REVIEW R7','Quãng đường dài hợp lệ, thời lượng 2 phút/dặm'),
    ('E1','harmful',1,'KEEP R2','Mã thanh toán sai'),
    ('E2','harmful',1,'KEEP R3','Đổi dấu số dặm'),
    ('E3','harmful',1,'KEEP R6','Đặt giờ trả trước giờ đón'),
    ('E4','harmful',1,'REVIEW R7','Sai hệ số đo quãng đường'),
    ('U','review',None,'REVIEW R2','Mã 8 chờ xác minh')]
fields=['payment_type','trip_distance','passenger_count','store_and_fwd_flag','tpep_pickup_datetime','tpep_dropoff_datetime']
def build(m,idx,split,scenarios,*,seed=None,out_dir="data/test"):
    if seed is None:
        seed=SEED+idx
    rng=Random(seed)
    groups=[x for x in design if not (idx==1 and x[0] in ('B1','U'))]
    # Pseudorandom order, stable tie-break and source identifiers. No labels used.
    base=sql(f"""select file_row_number,{','.join(fields)}
      from read_parquet('{paths[m]}',file_row_number=true)
      where payment_type in (1,2) and trip_distance between 1 and 10
       and passenger_count between 1 and 6 and store_and_fwd_flag in ('Y','N')
       and strftime(tpep_pickup_datetime,'%Y-%m')='{m}'
       and tpep_dropoff_datetime between tpep_pickup_datetime + interval 1 minute
                                  and tpep_pickup_datetime + interval 90 minute
      order by hash(file_row_number,{seed}), file_row_number limit {len(groups)*N}""").fetchall()
    assert len(base)==len(groups)*N
    rows=[]
    for group,(sid,kind,label,action,desc) in enumerate(groups):
        bad=[None,-1,9,99][idx]
        dt=[None,1,5,15][idx]
        scale=[None,2,10,5][idx]
        lo=[None,15,15,16][idx]
        detail=dict(B2=f' U[{lo},{lo+10}] mi, 0.01 mi steps',E1=f' = {bad}',E3=f' ({dt} min)',E4=f' x{scale}').get(sid,'')
        scenarios.append(dict(month=m,split=split,level='row',scenario=sid,kind=kind,label=label,n=N,seed=seed,expected_action=action,operation=desc+detail,evidence='SIM-01 / evidence/contract.md',source=paths[m]))
        for source,*values in base[group*N:(group+1)*N]:
            pay,d,pax,flag,start,end=values
            if sid=='B1': pay=7
            if sid=='B2':
                d=rng.randint(lo*100,(lo+10)*100)/100
                end=start+timedelta(seconds=round(d*120))
            if sid=='E1': pay=bad
            if sid=='E2': d=-d
            if sid=='E3': end=start-timedelta(minutes=dt)
            if sid=='E4': d=round(d*scale,6)
            if sid=='U': pay=8
            rows.append(dict(case_id=f'{m}:{source}',month=m,source_row_0=source,scenario=sid,label=label,
                             **dict(zip(fields,[pay,d,pax,flag,start,end])),
                             **{'original_'+k:v for k,v in zip(fields,values)}))
    path=f'{out_dir}/{m}.csv'
    save(path,rows)
    return path

def score(m,split,path,name,q,*,predicates=None,log_dir='experiment_logs'):
    if predicates is None:
        predicates=rules(q,name=='Contract')
    expr=','.join(f"case when ({v}) then '{k}' end" for k,v in predicates.items())
    sql(f"""create or replace table scored as select case_id, scenario, label, concat_ws('|',{expr}) as hits
            from read_csv_auto('{path}',sample_size=-1) order by case_id""")
    sql(f"""copy scored to '{log_dir}/{m}_{name}.csv' (header)""")
    def ratio(x,y): return x/y if y else None
    results=[]
    for sid,tp,fp,fn,tn in sql("""select coalesce(scenario,'ALL'),
        countif(label=1 and hits<>''),countif(label=0 and hits<>''),
        countif(label=1 and hits=''),countif(label=0 and hits='')
        from scored where label is not null group by grouping sets ((scenario),()) order by 1""").fetchall():
        results.append(dict(month=m,split=split,method=name,threshold_miles=q,scenario=sid,
            n=tp+fp+fn+tn,TP=tp,FP=fp,FN=fn,TN=tn,Precision=ratio(tp,tp+fp),Recall=ratio(tp,tp+fn),
            FPR=ratio(fp,fp+tn),F1=ratio(2*tp,2*tp+fp+fn)))
    return results

def main():
    verify()
    changes=sql("""select column_name from (select "column" as column_name from
      read_csv_auto('results/schema_diff.csv') where status!='unchanged' and status='added' and "after"='2025-01')""").fetchall()
    assert changes==[('cbd_congestion_fee',)]
    scenarios=[dict(month='2025-01',split='event',level='schema',scenario='S',kind='benign',label='benign_schema',n=1,seed='NA',expected_action='KEEP R1, document new field',operation='2024-12 → 2025-01: +cbd_congestion_fee DOUBLE',evidence='evidence/yellow.pdf p.1 + evidence/tlc.html',source='results/schema_diff.csv')]
    q0=limit99(months[0])
    r=rules(q0,True)['R2']
    assert json.loads(Path('experiment_logs/output.json').read_text())['exception'] in r
    checks=[]
    for when in ['2024-12-31 23:59:59','2025-01-01 00:00:00',None]:
        for code in [None,-1,*range(10),99]:
            hit=sql(f'select {r} from (select ?::bigint payment_type, ?::timestamp tpep_pickup_datetime)',params=[code,when]).fetchone()[0]
            expected=code not in range(7) and not (code==7 and when=='2025-01-01 00:00:00')
            assert hit==expected
            checks.append(dict(at=when,code=code,expected_alert=expected,actual_alert=hit))
    save('experiment_logs/boundary_tests.csv',checks)
    all_results=[]; details=[]; accepted=False
    for idx,split in enumerate(['pre','validation','holdout'],1):
        m=months[idx]
        if idx==3: assert accepted
        path=build(m,idx,split,scenarios)
        block={}
        for name,q in [('Static',q0),('Refit',limit99(months[idx-1])),('Contract',q0)]:
            results=score(m,split,path,name,q)
            for row in results:
                if row['scenario']=='ALL':
                    block[name]=row
                    all_results.append(row)
                else: details.append(row)
        if idx==2:
            a,b=block['Static'],block['Contract']
            accepted=b['FP']<a['FP'] and b['FN']<=a['FN']
            Path('experiment_logs/validation.json').write_text(json.dumps(dict(accepted=accepted,boundary_checks=len(checks),before=a,after=b,revised_violation_sql=r),indent=2))
    save('results/scenarios.csv',scenarios)
    save('results/baseline_results.csv',all_results)
    save('results/by_scenario.csv',details)
    Path('experiment_logs/environment.json').write_text(json.dumps(dict(duckdb=duckdb.__version__,python=sys.version,seed=SEED,per_scenario=N,commands=['sh download.sh','python profile.py','python benchmark.py']),indent=2))
if __name__=='__main__': main()
