#!/usr/bin/env python3
"""Run a full consecutive-loss d'Alembert analysis over the selected wallets."""

from __future__ import annotations

from run_strategy_analysis_common import run_strategy_cli
from SatoshiDice.strategies.alembert_consloss_strat import AlembertConsLoss


def main() -> int:
    return run_strategy_cli(
        AlembertConsLoss,
        (
            "Run a full stricter d'Alembert analysis from the existing DB, "
            "requiring streaks to start with a loss and include consecutive losses."
        ),
        default_export_prefix="alembert_consloss_stats",
        needs_min_length=True,
    )


if __name__ == "__main__":
    raise SystemExit(main())
