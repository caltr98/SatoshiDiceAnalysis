import sys
from pathlib import Path
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import LogNorm
import numpy as np

CHAINS = ("BTC", "BCH")
STRATEGIES = {"Flat": "Flat Betting", "M": "Martingale", "D": "D'Alembert"}
STYLE = {"font.size": 12, "xtick.labelsize": 12, "ytick.labelsize": 12, "axes.labelsize": 12,
         "axes.titlesize": 12, "pdf.fonttype": 42, "axes.linewidth": .65}
CMAP = plt.get_cmap("viridis")

def scale(groups):
    lows = [r.lower_n[r.lower_n > 0].min() / size for r, size in groups.values()]
    highest = max((r.num / r.den).max() for r, _ in groups.values())
    return LogNorm(100 * min(lows), 100), 10 ** np.ceil(np.log10(highest))

def rectangles(k, budgets, values, xmax):
    # Neighboring cells mapped to the same viridis color can share a vector path.
    starts = np.r_[0, np.flatnonzero((values[1:] != values[:-1]).any(axis=1)) + 1]
    edges = np.r_[budgets[starts], xmax]
    x = np.column_stack((edges[:-1], edges[1:], edges[1:], edges[:-1]))
    y = np.broadcast_to([k, k, k + 1, k + 1], x.shape)
    return PolyCollection(np.stack((x, y), axis=-1), facecolors=values[starts], edgecolors="face", linewidths=.18, antialiased=False)

def strips(ax, rows, size, metric, norm, xmax):
    for k, row in rows.groupby("k"):
        budgets = (row.num / row.den).to_numpy()
        assert np.all(np.diff(budgets) >= 0) and np.all(np.diff(row[metric]) >= 0)
        colors = CMAP(norm(np.ma.masked_equal(row[metric].to_numpy(), 0) * (100 / size)))
        ax.add_collection(rectangles(k, budgets, colors, xmax), autolim=False)

def heat_key(fig, norm):
    fig.text(.562, .159, "Starting budget (multiples of $s_1$)", ha="center")
    bar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=CMAP), cax=fig.add_axes([.56, .092, .395, .026]), orientation="horizontal")
    bar.set_ticks([v for v in (.01, .1, 1, 10, 100) if norm.vmin <= v <= norm.vmax])
    bar.ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f"{value:g}"))
    fig.text(.02, .077, "Streaks reaching target (%)", ha="left", va="center")
