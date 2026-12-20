from check_plot import verify_plot
from pathlib import Path
import csv,duckdb,sys
a=Path('.')
coins=['BTC','BCH']
db=duckdb.connect(config={'threads':2,'memory_limit':'4GB','temp_directory':'spill'})
def csvs(c,f):
    with open(a/f'{c}-{f}.csv',encoding='utf-8') as fp:
        return list(csv.DictReader(fp))
def r(c,i,f='streaks'):
    return {k:float(v) if v and v not in ('true','false') else v for k,v in csvs(c,f)[i-1].items()}
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter
sys.dont_write_bytecode=True
sys.path.insert(0,str(a))
import plot_ordering as po
levels=[float(x['target']) for x in csvs('BTC','grid')]
assert csvs('BTC','grid')==csvs('BCH','grid') and len(levels)==34
groups={}
for c in coins:
    curves=db.read_parquet(str(a/(c+'-curves.parquet'))).order("strategy,k,q").df()
    for i,k in enumerate(po.STRATEGIES,1):
        z=curves[curves.strategy==k]
        n=r(c,i)['streaks']
        assert set(z.k)==set(range(34)) and not z.isna().any().any()
        assert (z.num>=z.den).all() and (z.den>0).all() and (z.lower_n<=z.upper_n).all() and (z.upper_n<=n).all()
        assert (z.groupby('k').upper_n.diff().dropna()>=0).all()
        groups[c,k]=(z,n)
scales=po.scale(groups)
def panel(ax,c,k):
    po.strips(ax,*groups[c,k],'lower_n',*scales)
    ax.set(xscale='log',xlim=(1,scales[1]),ylim=(0,len(levels)),facecolor='#ededed')
    ax.set_xticks([1,10,100,1000],['1','10','100','1k'])
    ax.set_yticks([levels.index(v)+.5 for v in (0,1,10,100)],['>0','1','10','100'])
    ax.tick_params(which='both',length=0,pad=3)
with plt.rc_context(po.STYLE):
    fig,axes=plt.subplots(3,2,figsize=(6.2,4.65),sharex=True,sharey=True)
    fig.subplots_adjust(left=.151,right=.987,top=.918,bottom=.252,hspace=.29,wspace=.10)
    for row,k in enumerate(po.STRATEGIES):
        for col,c in enumerate(coins):
            panel(axes[row,col],c,k)
        axes[row,0].set_ylabel(po.STRATEGIES[k],labelpad=3)
    for ax,c in zip(axes[0],coins):
        ax.set_title(c,weight='bold',pad=5)
    fig.text(.017,.58,'Profit target (× opening stake)',rotation=90,ha="left",va="center")
    po.heat_key(fig,scales[0])
    fig.texts[-2].set_text('Starting bankroll (× opening stake)')
    fig.savefig(a/'budget_targets.pdf')
    verify_plot(fig,'budget_targets')
    plt.close(fig)
