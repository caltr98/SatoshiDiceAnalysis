"""
SatoshiDice
-----------
Main package for SatoshiDice blockchain gambling analysis.


Subpackages:
- core       : data models, database helpers, secret key logic, dice dictionary
- strategies : betting strategy implementations (Martingale, Alembert, FlatBet, WinrateFinder, WheelFinder)
- analysis   : SatoshiDiceAnalyzer orchestrator


Usage:
    from SatoshiDice.core import PlayerDiceProfile, HelperInterface, SatoshiDiceLogic
    from SatoshiDice.strategies import Martingale, Alembert, FlatBet, WinrateFinder
    from SatoshiDice.analysis import SatoshiDiceAnalyzer
"""


from .core import *

from .strategies import *

from .strategiesonlylosses import *

from .strategiesallwallets import *

from .analysis import *

