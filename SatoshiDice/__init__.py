"""
SatoshiDice
-----------
Main package for SatoshiDice blockchain gambling analysis.

Core symbols remain eagerly available. Strategy and analyzer classes are
resolved lazily so CLI and data-preparation workflows can run without pulling
in optional plotting dependencies at import time.
"""

from importlib import import_module

from .core import *  # noqa: F401,F403


_LAZY_EXPORTS = {
    "Martingale": (".strategies", "Martingale"),
    "Alembert": (".strategies", "Alembert"),
    "AlembertConsLoss": (".strategies", "AlembertConsLoss"),
    "FlatBet": (".strategies", "FlatBet"),
    "WinrateFinder": (".strategies", "WinrateFinder"),
    "WheelPatternFinder": (".strategies", "WheelPatternFinder"),
    "SatoshiDiceAnalyzer": (".analysis", "SatoshiDiceAnalyzer"),
}

__all__ = list(globals().keys()) + list(_LAZY_EXPORTS)


def __getattr__(name):
    if name not in _LAZY_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    module_name, attr_name = _LAZY_EXPORTS[name]
    module = import_module(module_name, __name__)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value
