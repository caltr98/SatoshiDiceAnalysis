#!/usr/bin/env python3
"""Rebuild global HTML plots from a saved plot payload JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


LOW_LEVEL_PLOT_BASENAMES = (
    "bot_vs_human",
    "{strategy_name}_bot_detection_overview",
    "{strategy_name}_bot_human_heatmap",
    "{strategy_name}_block_pos_distances",
    "{strategy_name}_block_height_distances",
    "{strategy_name}_block_height_zero_run_lengths",
)

OBSOLETE_PROFITABILITY_PLOT_BASENAMES = (
    "{strategy_name}_profit_per_bet_scatter",
    "{strategy_name}_profit_per_bet_binned_summary",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rebuild thesis-style global plots from a saved plot payload JSON."
    )
    parser.add_argument(
        "--payload",
        action="append",
        help="Path to a *_plot_payload.json file. Repeat to rebuild multiple payloads.",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Optional directory to scan recursively for *_plot_payload.json files.",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Optional override output directory. Defaults to the payload's parent directory.",
    )
    parser.add_argument("--title-font-size", type=int, default=26)
    parser.add_argument("--axis-title-font-size", type=int, default=22)
    parser.add_argument("--tick-font-size", type=int, default=18)
    parser.add_argument("--legend-font-size", type=int, default=16)
    parser.add_argument("--legend-title-font-size", type=int, default=18)
    parser.add_argument("--annotation-font-size", type=int, default=18)
    parser.add_argument("--text-font-size", type=int, default=18)
    parser.add_argument("--line-annotation-font-size", type=int, default=16)
    parser.add_argument("--height", type=int, default=760)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--zero-run-lower-cutoff", type=int, default=None)
    parser.add_argument("--zero-run-upper-cutoff", type=int, default=None)
    parser.add_argument(
        "--zero-run-overflow",
        choices=("drop", "separate", "clip"),
        default="drop",
        help="Overflow handling for the zero-distance run-length plot when cutoffs or custom bins are used.",
    )
    parser.add_argument(
        "--zero-run-bin",
        action="append",
        default=None,
        help="Custom inclusive range for the zero-distance run-length plot in LOW-HIGH or LOW-HIGH:LABEL format.",
    )
    return parser


def _load_payload(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _restore_counter_mapping(serialized_mapping, key_cast):
    restored = {}
    for address, counts in serialized_mapping.items():
        restored[address] = {key_cast(key): value for key, value in counts.items()}
    return restored


def _style_from_args(args):
    return {
        "title_font_size": args.title_font_size,
        "axis_title_font_size": args.axis_title_font_size,
        "tick_font_size": args.tick_font_size,
        "legend_font_size": args.legend_font_size,
        "legend_title_font_size": args.legend_title_font_size,
        "annotation_font_size": args.annotation_font_size,
        "text_font_size": args.text_font_size,
        "line_annotation_font_size": args.line_annotation_font_size,
        "height": args.height,
        "width": args.width,
    }


def _parse_zero_run_bins(values):
    if not values:
        return None
    parsed = []
    for raw_value in values:
        range_part, sep, label = raw_value.partition(":")
        low_text, dash, high_text = range_part.partition("-")
        if not dash:
            raise ValueError(f"Invalid --zero-run-bin value '{raw_value}'. Expected LOW-HIGH or LOW-HIGH:LABEL.")
        parsed.append((int(low_text), int(high_text), label if sep else None))
    return parsed


def _remove_low_level_plot_outputs(output_dir: Path, strategy_name: str):
    for template in LOW_LEVEL_PLOT_BASENAMES:
        base_name = template.format(strategy_name=strategy_name)
        for suffix in (".html", ".pdf"):
            path = output_dir / f"{base_name}{suffix}"
            if path.exists():
                path.unlink()


def _remove_obsolete_profitability_plot_outputs(output_dir: Path, strategy_name: str):
    for template in OBSOLETE_PROFITABILITY_PLOT_BASENAMES:
        base_name = template.format(strategy_name=strategy_name)
        for suffix in (".html", ".pdf"):
            path = output_dir / f"{base_name}{suffix}"
            if path.exists():
                path.unlink()


def _iter_payload_paths(args):
    seen = set()
    if args.payload:
        for payload in args.payload:
            path = Path(payload).resolve()
            if path not in seen:
                seen.add(path)
                yield path

    if args.root:
        root = Path(args.root).resolve()
        for path in sorted(root.rglob("*_plot_payload.json")):
            if path not in seen:
                seen.add(path)
                yield path


def rebuild_payload(payload_path: Path, output_dir: Path | None, style):
    try:
        from PlotFunctions import (
            plot_aggregated_base_bet_amount_histogram_from_counts,
            plot_aggregated_streak_length_histogram_from_counts,
            plot_aggregated_streaks_outcome_summary_from_counts,
            plot_global_avg_streak_profit_loss_from_samples,
            plot_streak_gain_boxplot_from_samples,
            create_bot_or_human_histogram_from_counts,
            plot_bot_detection_overview_from_counts,
            plot_bot_human_heatmap_from_matrix,
            plot_address_change_histogram_from_counts,
            plot_address_change_bot_heatmap_from_counts,
            plot_consecutive_block_pos_histogram_from_counts,
            plot_block_height_distance_histogram_from_counts,
            plot_same_block_height_run_length_histogram_from_counts,
            plot_wallet_winrates_from_records,
            plot_winrate_vs_strategy_from_records,
            plot_wallet_profit_leaderboard_from_rows,
            plot_net_btc_scatter_from_series,
            plot_net_btc_binned_summary_from_series,
        )
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "Plot rebuilding requires the plotting dependencies to be installed. "
            "Install at least plotly, matplotlib, and seaborn."
        ) from exc

    payload = _load_payload(payload_path)
    strategy_name = payload["strategy_name"]
    target_dir = output_dir or payload_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    _remove_obsolete_profitability_plot_outputs(target_dir, strategy_name)

    address_streak_lengths = _restore_counter_mapping(payload.get("address_streak_lengths", {}), int)
    address_base_bets = _restore_counter_mapping(payload.get("address_base_bets", {}), float)
    address_outcomes = payload.get("address_outcomes", {})
    wallet_winrate_records = payload.get("wallet_winrate_records", {})
    winrate_comparison = payload.get("winrate_comparison", {})
    expected_win_rates = payload.get("expected_win_rates", {})
    bot_detection_counts = payload.get("bot_detection_counts", {})
    bot_heatmap_matrix = payload.get("bot_heatmap_matrix", [[0, 0, 0], [0, 0, 0], [0, 0, 0]])
    address_change_counts = {int(key): value for key, value in payload.get("address_change_counts", {}).items()}
    address_change_bot_counts = {
        label: {int(key): value for key, value in counts.items()}
        for label, counts in payload.get("address_change_bot_counts", {}).items()
    }
    bet_block_pos_distances = {int(key): value for key, value in payload.get("bet_block_pos_distances", {}).items()}
    streak_block_pos_distances = {int(key): value for key, value in payload.get("streak_block_pos_distances", {}).items()}
    bet_block_height_distances = {int(key): value for key, value in payload.get("bet_block_height_distances", {}).items()}
    streak_block_height_distances = {int(key): value for key, value in payload.get("streak_block_height_distances", {}).items()}
    bet_same_block_height_run_lengths = {
        int(key): value for key, value in payload.get("bet_same_block_height_run_lengths", {}).items()
    }
    streak_same_block_height_run_lengths = {
        int(key): value for key, value in payload.get("streak_same_block_height_run_lengths", {}).items()
    }
    streak_profit_samples = payload.get("streak_profit_samples", [])
    streak_loss_samples = payload.get("streak_loss_samples", [])
    wallet_profit_leaderboard_top_rows = payload.get("wallet_profit_leaderboard_top_rows", [])
    wallet_profit_leaderboard_total_rows = payload.get(
        "wallet_profit_leaderboard_total_rows",
        len(wallet_profit_leaderboard_top_rows),
    )
    wallet_total_bets_series = payload.get("wallet_total_bets_series", [])
    wallet_net_btc_series = payload.get("wallet_net_btc_series", [])

    if payload.get("has_streak_data"):
        plot_aggregated_streak_length_histogram_from_counts(
            address_streak_lengths,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_aggregated_base_bet_amount_histogram_from_counts(
            address_base_bets,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_aggregated_streaks_outcome_summary_from_counts(
            address_outcomes,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_global_avg_streak_profit_loss_from_samples(
            streak_profit_samples,
            streak_loss_samples,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_streak_gain_boxplot_from_samples(
            streak_profit_samples,
            streak_loss_samples,
            strategy_name,
            str(target_dir),
            style=style,
        )
        create_bot_or_human_histogram_from_counts(
            payload.get("human_wallets", 0),
            payload.get("bot_wallets", 0),
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_bot_detection_overview_from_counts(
            bot_detection_counts,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_bot_human_heatmap_from_matrix(
            bot_heatmap_matrix,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_address_change_histogram_from_counts(
            address_change_counts,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_address_change_bot_heatmap_from_counts(
            address_change_bot_counts,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_wallet_profit_leaderboard_from_rows(
            wallet_profit_leaderboard_top_rows,
            strategy_name,
            str(target_dir),
            style=style,
            total_rows=wallet_profit_leaderboard_total_rows,
        )
        plot_net_btc_scatter_from_series(
            wallet_total_bets_series,
            wallet_net_btc_series,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_net_btc_binned_summary_from_series(
            wallet_total_bets_series,
            wallet_net_btc_series,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_consecutive_block_pos_histogram_from_counts(
            bet_block_pos_distances,
            streak_block_pos_distances,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_block_height_distance_histogram_from_counts(
            bet_block_height_distances,
            streak_block_height_distances,
            strategy_name,
            str(target_dir),
            style=style,
        )
        plot_same_block_height_run_length_histogram_from_counts(
            bet_same_block_height_run_lengths,
            streak_same_block_height_run_lengths,
            strategy_name,
            str(target_dir),
            style=style,
            lower_cutoff=getattr(rebuild_payload, "_zero_run_lower_cutoff", None),
            upper_cutoff=getattr(rebuild_payload, "_zero_run_upper_cutoff", None),
            custom_bins=getattr(rebuild_payload, "_zero_run_bins", None),
            overflow=getattr(rebuild_payload, "_zero_run_overflow", "drop"),
        )
        if strategy_name != "WinrateFinder":
            plot_winrate_vs_strategy_from_records(
                winrate_comparison,
                strategy_name,
                str(target_dir),
                style=style,
            )

    if wallet_winrate_records:
        plot_wallet_winrates_from_records(
            wallet_winrate_records,
            expected_win_rates,
            strategy_name,
            str(target_dir),
            style=style,
        )

    print(f"Rebuilt plots from '{payload_path}' into '{target_dir}'.")


def main() -> int:
    args = build_parser().parse_args()
    payload_paths = list(_iter_payload_paths(args))
    if not payload_paths:
        raise SystemExit("Provide --payload or --root so there is at least one plot payload JSON to rebuild.")

    style = _style_from_args(args)
    rebuild_payload._zero_run_lower_cutoff = args.zero_run_lower_cutoff
    rebuild_payload._zero_run_upper_cutoff = args.zero_run_upper_cutoff
    rebuild_payload._zero_run_bins = _parse_zero_run_bins(args.zero_run_bin)
    rebuild_payload._zero_run_overflow = args.zero_run_overflow
    output_dir = Path(args.output_dir).resolve() if args.output_dir else None
    for payload_path in payload_paths:
        rebuild_payload(payload_path, output_dir, style)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
