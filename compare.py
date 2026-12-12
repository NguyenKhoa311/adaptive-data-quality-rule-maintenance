"""Paired bars, both axes fixed at 0-100%. Requires Pillow and Arial or DejaVu Sans."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import csv,os
os.chdir(Path(__file__).resolve().parent)
with open('results/baseline_results.csv',encoding='utf-8-sig') as f:
    rows=[r for r in csv.DictReader(f) if r['split']=='holdout']
im=Image.new('RGB',(1660,430),'white')
g=ImageDraw.Draw(im)
ink='#163249'
def label(x,y,text,size=34,anchor='lm',bold=False,color=ink):
    file=Path('/System/Library/Fonts/Supplemental')/('Arial Bold.ttf' if bold else 'Arial.ttf')
    font=ImageFont.truetype(str(file) if file.exists() else ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),size)
    g.text((x,y),text,font=font,anchor=anchor,fill=color)
for i,(metric,title) in enumerate([('FPR','FPR  ·  Cảnh báo sai'),('Recall','Recall  ·  Phát hiện lỗi')]):
    x=228+724*i
    label(x,40,title,38,bold=True)
    for val in [0,25,50,75,100]:
        pos=x+val*6
        g.line((pos,93,pos,357),fill='#d6e0e7',width=2)
        label(pos,389,f'{val}%',29,'mm',color='#466176')
    for j,row in enumerate(rows):
        y=132+90*j
        if not i: label(15,y,row['method'],36,bold=True)
        v=Decimal(row[metric])*100
        end=x+float(v)*6
        g.rectangle((x,y-23,end,y+23),fill=['#264762','#697b90','#00766a'][j])
        label(end+14,y,str(v.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)).replace('.',',')+'%',32,bold=True)
im.save('results/fpr_recall.png')
