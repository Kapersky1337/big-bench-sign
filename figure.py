"""Recover the published curve and compare it to the independently replayed scores.

Usage: python3 -B figure.py [path-to-linearities.pdf] [path-to-aggregate.csv]
Requires pypdf. Does not copy the original graphic.
"""
import csv, hashlib, io, itertools, math, re, sys
from pathlib import Path
from urllib.request import urlopen
from pypdf import PdfReader
REV='092b196c1f8f14a54bbc62f24759d43bde46dd3b'
URL='https://media.githubusercontent.com/media/google/BIG-bench/'+REV+'/docs/paper/figures/linearities.pdf'
SHA='eb2fd11596863b60c93d7beeb8fa09a46ce95a74daeff52cccdefba16b26e268'
def linearity(series):
    bottom,top=min(series),max(series)
    sign=1 if series.index(top)>series.index(bottom) else -1
    return sign*(top-bottom)/math.sqrt(sum((x-y)**2 for x,y in zip(series,series[1:]))/(len(series)-1))
def readfig(content):
    if hashlib.sha256(content).hexdigest()!=SHA:raise ValueError('Different figure asset')
    panel=PdfReader(io.BytesIO(content)).pages[0].get_contents().get_data().decode('latin1').split('(unit_conversion) Tj ET')[0]
    # Legend and curve share the same stroke color. This is the sixth line.
    legend=re.findall(r'([.0-9]+ [.0-9]+ [.0-9]+) RG /DeviceRGB cs',panel)[-1]
    assert panel.count(legend+' RG /DeviceRGB cs')==2
    series=panel.split(legend+' RG /DeviceRGB cs')[1]
    steps=[float(v) for v in re.findall(r'1 0 0 1 [0-9.]+ ([-.0-9]+) cm /M5 Do',series)]
    points=list(itertools.accumulate(steps))
    vertices=[float(v) for v in re.findall(r'^\d+\.\d+ (\d+\.\d+) [ml]$',series.split("S",1)[0],re.M)]
    assert len(points)==len(vertices)==12 and max(abs(a-b) for a,b in zip(points,vertices))<1e-6
    ticks=[float(y) for y in re.findall(r'^51\.41875 ([.0-9]+) m\n339\.38275 \1 l',panel,re.M)]
    ticks=[t for t in ticks if 69<t<305]
    assert len(ticks)==8 and all('('+str(i*10)+') Tj ET' in panel for i in range(8))
    scale=(ticks[-1]-ticks[0])/70
    return [(y-ticks[0])/scale for y in points]
def main():
    if not __debug__:raise ValueError('Assertions required')
    raw=Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urlopen(URL,timeout=50).read()
    curve=readfig(raw)
    with open(sys.argv[2] if len(sys.argv)>2 else 'aggregate.csv') as f:
        rows=list(csv.DictReader(f))
    sizes=['2m','16m','53m','125m','244m','422m','1b','2b','4b','8b','27b','128b']
    scores={(r['config'],int(r['shots'])):r for r in rows}
    matches=[]
    for t,shot in itertools.product([0,1],range(4)):
        series=[scores['full-log_BIG-G_'+size+'_T='+str(t),shot] for size in sizes]
        error=max(abs(a-float(b['original'])) for a,b in zip(curve,series))
        if error<1e-6:matches.append((t,shot,error,series))
    assert len(matches)==1 and matches[0][0:2]==(0,1)
    t,shot,err,series=matches[0]
    print('One match among eight dense curves. Temperature',t,'examples',shot,'maximum absolute residual',err)
    print('size,figure,archive,corrected')
    for size,fig,row in zip(sizes,curve,series):print(size,format(fig,'.8f'),row['original'],row['corrected'],sep=',')
    for label in ('original','corrected'):
        seq=[float(r[label]) for r in series]
        print(label, 'linearity',format(linearity(seq),'.8f'), '27b minus 8b',format(seq[10]-seq[9],'.8f'))
if __name__=='__main__':main()
