"""
palette.py
----------
Shared high-contrast, colorblind-safe palette for all project plots.
"""

from __future__ import annotations


DISTINCT_PALETTE = [
    "#0072B2",  # blue
    "#D55E00",  # vermillion
    "#009E73",  # bluish green
    "#CC79A7",  # reddish purple
    "#E69F00",  # orange
    "#56B4E9",  # sky blue
    "#F0E442",  # yellow
    "#000000",  # black
]

MATCH_COLOR = "#0072B2"
MISMATCH_COLOR = "#D55E00"
MISSING_COLOR = "#7A7A7A"
WIN_COLOR = "#009E73"
LOSS_COLOR = "#D55E00"
PROFIT_COLOR = "#0072B2"
NET_LOSS_COLOR = "#CC79A7"
HUMAN_COLOR = "#0072B2"
BOT_COLOR = "#E69F00"
REFERENCE_LINE_COLOR = "#CC79A7"
EQUALITY_LINE_COLOR = "#595959"
EDGE_NEUTRAL_COLOR = "#5B5B5B"
NODE_DEFAULT_COLOR = "#5B6C8F"
NODE_HIGHLIGHT_COLOR = "#E69F00"


def get_distinct_color(index: int) -> str:
    return DISTINCT_PALETTE[index % len(DISTINCT_PALETTE)]


def get_strategy_display_name(strategy_name: str) -> str:
    if strategy_name == "Alembert":
        return "D'Alembert"
    return strategy_name
