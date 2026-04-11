#!/usr/bin/env python3
"""Run a full FlatBet analysis over the selected wallet population."""

from __future__ import annotations

from run_strategy_analysis_common import run_strategy_cli
from SatoshiDice.strategies.flatbet_strat import FlatBet


def main() -> int:
    return run_strategy_cli(
        FlatBet,
        (
            "Run a full FlatBet analysis from the existing DB, using wager_events "
            "by default and producing thesis-style global outputs."
        ),
        default_export_prefix="flatbet_stats",
        needs_min_length=True,
    )


if __name__ == "__main__":
    raise SystemExit(main())
