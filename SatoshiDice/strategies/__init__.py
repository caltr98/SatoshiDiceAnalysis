"""
SatoshiDice.strategies
----------------------
Betting strategy implementations.


Modules:
- WinrateStrategy   : WinrateFinder — general win rate analysis
- MartingaleStrategy: Martingale    — double on loss strategy
- AlembertStrategy  : Alembert      — increase/decrease by base unit strategy
- FlatbetStrategy   : FlatBet       — constant bet amount strategy
- WheelFinder       : WheelPatternFinder — BFS graph traversal for wheel patterns
"""

from .winrate_strat import *
from .martingale_strat import *
from .alembert_strat import *
from .flatbet_strat import *
from .wheel_strat import *

