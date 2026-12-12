"""Render the schema comparison directly from the CSV files (optional Pillow)."""
import csv,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
os.chdir(Path(__file__).resolve().parent)
def data(name):
    with open(f'results/{name}.csv',encoding='utf-8-sig') as f: return list(csv.DictReader(f))
p=data('data_profile')
d=[x for x in data('schema_diff') if x['before']=='2024-12']
added,=[x for x in d if x['status']=='added']
assert all(x['status']=='unchanged' or x==added for x in d)
img=Image.new('RGB',(1600,510),'white')
g=ImageDraw.Draw(img)
navy='#123452'; green='#006558'
def label(x,y,s,size=36,color=navy,bold=False):
    font='Arial Bold' if bold else 'Arial'
    path=Path('/System/Library/Fonts/Supplemental')/(font+'.ttf')
    f=ImageFont.truetype(str(path) if path.exists() else ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),size)
    g.text((x,y),s,font=f,fill=color,anchor='mm')
for i,month in enumerate(['2024-11','2024-12','2025-01','2025-02']):
    center=200+i*400
    rows=[r for r in p if r['month']==month]
    label(center,45,month[-2:]+'/'+month[:4],41,navy,True)
    label(center,110,f"{int(rows[0]['records']):,}".replace(',','.')+' dòng',35)
    label(center,175,f"{len(rows)} cột",45,green if i>1 else navy,True)
    g.rectangle((center-179,236,center+178,295),fill='#e0f3ee' if i>1 else '#f1f4f7')
    label(center,266,'Có cột phí mới' if i>1 else 'Chưa có cột phí',33,green if i>1 else navy)
g.rectangle((21,310,1578,397),fill=navy)
label(800,354,f"{len(d)-1} cột giữ nguyên tên và kiểu dữ liệu",39,'white',True)
g.rectangle((821,407,1578,502),fill=green)
label(1200,454,'+ '+added['column']+'  (DOUBLE)',36,'white',True)
label(400,454,'Không có cột bị loại bỏ',35)
img.save('results/schema_diff.png')
