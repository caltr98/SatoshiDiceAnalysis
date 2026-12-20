"""Figure 3, using the journal build_figures.py calibration panels."""
import sys
from pathlib import Path
import duckdb
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

sample=sys.argv[1]
assert sample in ('BCH-base','BCH','BCH-unresolved')
scale=12/6.5
plt.rcParams.update({'axes.spines.top':False, 'axes.spines.right':False,'pdf.fonttype':42})
db=duckdb.connect(config={'threads':2,'memory_limit':'4GB'})

def calibration_data(name):
    chain=name.split('-')[0]
    path=Path(name)/f'{chain}-calibration.csv'
    return db.execute('SELECT game,bets,gap_pp FROM read_csv_auto(?) ORDER BY game',[str(path)]).fetchall()

def calibration_panel(ax,data,title):
    y=np.arange(len(data))
    gaps=[r[2] for r in data]
    colors=['#2166ac' if v>=0 else '#b2182b' for v in gaps]
    ax.hlines(y,0,gaps,color=colors,linewidth=1.5*scale)
    ax.scatter(gaps,y,color=colors,s=5*scale*scale)

def label_calibration(ax,data,title):
    ax.set_yticks(np.arange(len(data)),[f'{a[:10]} ({n:,})' for a,n,_ in data],fontsize=12)
    ax.axvline(0,color='0.35',ls='--',lw=.6*scale)
    ax.set_title(title,fontsize=8*scale)
    ax.tick_params(axis='x',labelsize=7*scale)
    ax.grid(axis='x',alpha=.2)

def label_checks(ax,renderer):
    boxes=[t.get_window_extent(renderer) for t in ax.get_yticklabels()]
    gaps=[b.y0-a.y1 for a,b in zip(boxes,boxes[1:])]
    print(ax.get_title(),len(boxes),'minimum label clearance',min(gaps))
    assert min(gaps)>0

btc,bch=calibration_data('BTC'),calibration_data(sample)
cut=(len(btc)+1)//2
fig,axes=plt.subplots(1,3,figsize=(5.9*scale,1.77*scale),layout='constrained')
for ax,data,title in zip(axes,(btc[:cut],btc[cut:],bch),('BTC','BTC (cont.)','BCH')):
    calibration_panel(ax,data,title)
    label_calibration(ax,data,title)
fig.canvas.draw()
for ax in axes:
    label_checks(ax,fig.canvas.get_renderer())
fig.savefig(Path(sample)/'address_calibration.pdf',bbox_inches='tight',pad_inches=.08*scale)
plt.close(fig)
