#!/usr/bin/env python3
"""Run a full Winrate analysis over the selected wallet population."""

from __future__ import annotations

from run_strategy_analysis_common import run_strategy_cli
from SatoshiDice.strategies.winrate_strat import WinrateFinder


def main() -> int:
    return run_strategy_cli(
        WinrateFinder,
        (
            "Run a full Winrate analysis from the existing DB, using wager_events "
            "by default and producing thesis-style global outputs."
        ),
        default_export_prefix="winrate_stats",
        needs_min_length=False,
    )


if __name__ == "__main__":
    raise SystemExit(main())
