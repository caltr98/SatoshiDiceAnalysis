from pathlib import Path
import sys
import duckdb
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter
from check_plot import verify_plot
out=Path('.')
db=duckdb.connect(config={'threads':2,'memory_limit':'4GB','temp_directory':'spill'})
plt.rcParams.update({'font.size': 12, 'pdf.fonttype': 42, 'axes.spines.top': False,
                     'axes.spines.right': False, 'axes.linewidth': 0.7})
strategies = ['Flat Betting', 'Martingale', "D’Alembert"]
colors = {'BTC': '#176ab5', 'BCH': '#bf5508'}
fields = ['n', 'heights', 'net_usd', 'identity']
captions = ['Steps', 'Block span + 1', 'Net per streak (USD)', 'Net per identity (USD)']
def frequencies(field,coin,rule):
    sql=f"select x,n from '{coin}-distribution.parquet' where rule=? and field=? order by x"
    table=db.execute(sql,[rule,field]).fetchnumpy()
    x,n=table['x'],table['n']
    assert np.isfinite(x).all() and (np.diff(x)>0).all() and (n>0).all()
    return x,n

def draw(ax, field, coin, rule):
    x, n = frequencies(field, coin, rule)
    tail = field in ('n', 'heights')
    y = (n.sum() - n.cumsum() + n if tail else n.cumsum()) / n.sum()
    ax.step(x, y, where='pre' if tail else 'post', c=colors[coin], lw=1.5, label=coin)
    print(coin, rule, field, n.sum(), x.min(), x.max(), float(y[0]), float(y[-1]))
def signed_axis(ax):
    ax.set_xscale('symlog', linthresh=1)
    ax.set_xticks([-1e4, 0, 1e4], ['−10k', '0', '10k'])
    ax.minorticks_off()
def positive_axis(ax, field):
    ax.set_xscale('log')
    ticks = [2, 10, 100, 1000] if field == 'n' else [1, 100, 10000]
    ticks = [v for v in ticks if v <= ax.get_xlim()[1]]
    ax.set_xticks(ticks, [str(v) if v<1000 else f'{v//1000}k' for v in ticks])
    ax.minorticks_off()
def style(ax, field):
    ax.set(ylim=(-.02, 1.02), yticks=[0, .5, 1])
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis='y', alpha=.25)
    ax.tick_params(pad=2)
    positive_axis(ax, field) if field in ('n','heights') else signed_axis(ax)
def row_label(ax, index):
    y = ax.get_position().y0 - .050
    direction = 'at least' if index < 2 else 'at most'
    fig.text(.56, y, f'{captions[index]}  ({direction})', va='top', ha='center')
fig, grid = plt.subplots(4, 3, figsize=(6.3, 6.7), sharey=True)
fig.subplots_adjust(left=.11, right=.972, top=.89, bottom=.105, wspace=.23, hspace=1.08)
for row, field in enumerate(fields):
    for col, ax in enumerate(grid[row]):
        for coin in colors:
            draw(ax, field, coin, col+1)
        style(ax, field)
        if not row:
            ax.set_title(strategies[col], fontsize=12, weight='bold')
    row_label(grid[row,0], row)
fig.legend(*grid[0,0].get_legend_handles_labels(), loc='upper center', ncol=2, frameon=False)
fig.savefig(out/'fixed_comparison.pdf', dpi=300)
verify_plot(fig,'fixed_comparison')
plt.close(fig)
