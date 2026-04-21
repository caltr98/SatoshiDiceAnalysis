"""
SatoshiDice.strategies
----------------------
Betting strategy implementations with lazy imports so non-plotting CLI paths
do not pull in optional visualization dependencies at import time.
"""

from importlib import import_module


_LAZY_EXPORTS = {
    "WinrateFinder": (".winrate_strat", "WinrateFinder"),
    "Martingale": (".martingale_strat", "Martingale"),
    "Alembert": (".alembert_strat", "Alembert"),
    "AlembertConsLoss": (".alembert_consloss_strat", "AlembertConsLoss"),
    "FlatBet": (".flatbet_strat", "FlatBet"),
    "WheelPatternFinder": (".wheel_strat", "WheelPatternFinder"),
}

__all__ = list(_LAZY_EXPORTS)


def __getattr__(name):
    if name not in _LAZY_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    module_name, attr_name = _LAZY_EXPORTS[name]
    module = import_module(module_name, __name__)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value
