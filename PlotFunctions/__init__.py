"""
HistogramPlots
--------------
Package containing all visualization functions for SatoshiDice analysis.

Modules:
- network_plots    : pyvis network graphs (wheel, martingale, alembert, flatbet)
- streak_plots     : streak length and outcome distributions
- bet_plots        : base bet amounts, fees, binomial graphs
- timing_plots     : time deltas between bets, bot detection
- validation_plots : algorithm validation (mismatches, days back to fix)
- comparison_plots : cross-strategy and cross-wallet win rate comparisons

Usage:
    from HistogramPlots import create_streak_length_histogram
    from HistogramPlots import plot_mismatch_by_timestamp
    from HistogramPlots import *
"""

from .network_plots import *

from .streak_plots import *

from .bet_plots import *

from .validation_plots import *

from .comparison_plots import *

from .bot_detection_plots import *
