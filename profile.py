"""Profile immutable TLC Parquets and evaluate the frozen rule set."""
from pathlib import Path
import csv, hashlib, os, sys, json
import duckdb

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
for folder in ('results','experiment_logs','data/test'):
    Path(folder).mkdir(parents=True,exist_ok=True)
months = ['2024-11','2024-12','2025-01','2025-02']
paths = {m:f'data/raw/yellow_tripdata_{m}.parquet' for m in months}
db = duckdb.connect(config={'threads':4,'memory_limit':'2GB'})
sql = db.sql

def save(path,rows):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def verify():
    for line in Path('evidence/SHA256SUMS').read_text().splitlines():
        digest, file = line.split()
        with open(file,'rb') as f:
            actual=hashlib.file_digest(f,'sha256').hexdigest()
        if actual!=digest:
            if file.startswith('data/'):
                raise ValueError(f'{file} changed. Review source version before rerunning.')
            print('Reference document changed:',file)

def limit99(m):
    return sql(f"""select quantile_disc(trip_distance,0.99) from '{paths[m]}'
                   where trip_distance>=0 and isfinite(trip_distance)""").fetchone()[0]

def rules(q, revised=False):
    # Every expression is a violation. SQL NULL is ignored for optional fields.
    return {
      'R2':"payment_type IS NULL OR payment_type NOT IN (0,1,2,3,4,5,6)" + ("" if not revised else
        " AND NOT (payment_type=7 AND coalesce(tpep_pickup_datetime >= TIMESTAMP '2025-01-01',false))"),
      'R3':"trip_distance IS NULL OR NOT isfinite(trip_distance) OR trip_distance<0",
      'R4':"passenger_count<0 OR passenger_count<>floor(passenger_count)",
      'R5':"store_and_fwd_flag NOT IN ('Y','N')",
      'R6':"tpep_pickup_datetime IS NULL OR tpep_dropoff_datetime IS NULL OR tpep_dropoff_datetime<tpep_pickup_datetime",
      'R7':f"trip_distance>{q}"}

def profile():
    verify()
    q=limit99(months[0])
    tests=rules(q)
    schema_check="typeof(tpep_pickup_datetime)='TIMESTAMP' AND typeof(tpep_dropoff_datetime)='TIMESTAMP' AND typeof(payment_type) IN ('INTEGER','BIGINT') AND typeof(trip_distance)='DOUBLE'"
    notes=[
      ('schema','Kiểu hai mốc thời gian, mã thanh toán và quãng đường theo tệp 11/2024','4 cột bắt buộc','Chấp nhận cột bổ sung và mã INT32/64','Thêm phí được phép'),
      ('row','Từ điển TLC tr. 1, mã 0–6. Bắt buộc có mã theo giả định thử nghiệm','payment_type','0 và 6 hợp lệ. Mã 7 chỉ trong hợp đồng mô phỏng','9 vi phạm'),
      ('row','Số dặm đo được phải hữu hạn, không âm và có giá trị theo thiết kế','trip_distance','Cho phép 0. Không áp dụng cho khoản tiền hoàn trả','−1 vi phạm'),
      ('row','Số người là số nguyên không âm theo ngữ nghĩa TLC','passenger_count có giá trị','Bỏ qua NULL, không đặt giới hạn sức chứa','−2 vi phạm'),
      ('row','Cờ lưu tại thiết bị theo từ điển TLC tr. 1','store_and_fwd_flag có giá trị','Bỏ qua NULL','X vi phạm'),
      ('row','Thời điểm ngắt đồng hồ không trước lúc bật, yêu cầu đủ hai mốc','Hai mốc thời gian địa phương','Chấp nhận bằng nhau, xem xét thủ công khi đổi giờ mùa hè','Trả sớm 5 phút vi phạm'),
      ('row','P99 rời rạc trên quãng đường hữu hạn không âm tháng 11/2024','trip_distance, dặm','Chỉ cảnh báo để xem xét, chuyến xa có thể hợp lệ',f'{q+1} gây cảnh báo')]
    save('results/dq_rules.csv',[dict(rule_id=k,level=n[0],violation_sql=v,basis=n[1],scope=n[2],exceptions=n[3],example=n[4],effective='2024-11 (simulation)') for (k,v),n in zip({'R1':f'NOT ({schema_check})',**tests}.items(),notes)])
    prof=[]; diffs=[]; counts=[]; previous={}; schemas=[]
    for i,(m,path) in enumerate(paths.items()):
        print('Profiling',m,flush=True)
        rel=f"'{path}'"
        fields={r[0]:r[1] for r in sql(f'describe select * from {rel}').fetchall()}
        physical={r[0]:r[1:] for r in sql(f"select name,type,converted_type,repetition_type from parquet_schema({rel}) where type is not null").fetchall()}
        current={n:(t,*physical[n]) for n,t in fields.items()}
        n=sql(f'select count(*) from {rel}').fetchone()[0]
        for j,(col,t) in enumerate(fields.items(),1):
            x=f'"{col}"'
            quant=f'quantile_disc({x},[0.01,0.5,0.99])' if t!='VARCHAR' else 'NULL'
            nulls,d,lo,hi,p=sql(f'select count(*)-count({x}),count(distinct {x}),min({x}),max({x}),{quant} from {rel}').fetchone()
            prof.append(dict(month=m,records=n,columns=len(fields),position=j,column=col,duckdb_type=t,physical=physical[col][0],annotation=physical[col][1],repetition=physical[col][2],nulls=nulls,null_rate=nulls/n,distinct_nonnull=d,minimum=lo,maximum=hi,**dict(zip(['p01','p50','p99'],p or [None]*3))))
        changes=[]
        if i:
            for col in dict.fromkeys([*previous,*current]):
                a,b=previous.get(col),current.get(col)
                status='added' if not a else 'removed' if not b else 'type_changed' if a[:3]!=b[:3] else 'repetition_changed' if a!=b else 'unchanged'
                fmt=lambda value:' / '.join(str(x) for x in value if x) if value else ''
                diffs.append(dict(before=months[i-1],after=m,column=col,old=fmt(a),new=fmt(b),status=status,evidence='evidence/yellow.pdf p.1 + evidence/tlc.html' if status=='added' and col=='cbd_congestion_fee' else 'Parquet metadata'))
                if status!='unchanged': changes.append(f'{status} {col}')
        previous=current
        check=sql(f"select {schema_check} from {rel} limit 1").fetchone()[0]
        schemas.append(dict(month=m,R1_pass=check,change=' | '.join(changes) or ('reference' if not i else 'none'),cbd_present='cbd_congestion_fee' in current,exact_match_november=current==reference if i else True))
        if not i: reference=current
        expr=[f'coalesce(({e}),false)' for e in tests.values()]
        totals=sql("select "+','.join(f'countif({e})' for e in expr+[' OR '.join(expr)])+f" from {rel}").fetchone()
        counts.append(dict(month=m,records=n,**dict(zip([*tests,'any_alert'],totals)),alert_rate=totals[-1]/n))
        save('results/data_profile.csv',prof)
    save('results/schema_diff.csv',diffs)
    save('results/schema_results.csv',schemas)
    save('results/raw_alerts.csv',counts)
    print(counts)

if __name__=='__main__':
    profile()
