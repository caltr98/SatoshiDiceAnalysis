#!/usr/bin/env python3
"""Summarize weighted block-height distance stats from saved plot payloads."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Compute weighted mean and standard deviation of block-height distances "
            "for all-bets and streak-bets series stored in *_plot_payload.json files."
        )
    )
    parser.add_argument(
        "--payload",
        action="append",
        default=[],
        help="Path to a *_plot_payload.json file. Repeat to summarize multiple payloads.",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Optional directory to scan recursively for *_plot_payload.json files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of a human-readable report.",
    )
    return parser


def resolve_payloads(payload_args: list[str], root: str | None) -> list[Path]:
    payloads = [Path(path) for path in payload_args]

    if root:
        root_path = Path(root)
        payloads.extend(sorted(root_path.rglob("*_plot_payload.json")))

    unique_payloads: list[Path] = []
    seen = set()
    for path in payloads:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique_payloads.append(path)

    if not unique_payloads:
        raise SystemExit("pass --payload <file> or --root <dir>")

    return unique_payloads


def weighted_stats(distance_counts: dict[str, int]) -> dict[str, float | int | None]:
    pairs = []
    for raw_distance, raw_count in distance_counts.items():
        count = int(raw_count)
        if count <= 0:
            continue
        pairs.append((int(raw_distance), count))
    pairs.sort()

    total = sum(count for _, count in pairs)
    if total == 0:
        return {
            "comparisons": 0,
            "mean_distance": None,
            "population_stdev": None,
            "sample_stdev": None,
            "min_distance": None,
            "max_distance": None,
        }

    weighted_sum = sum(distance * count for distance, count in pairs)
    mean = weighted_sum / total
    variance_numer = sum(((distance - mean) ** 2) * count for distance, count in pairs)
    population_variance = variance_numer / total
    sample_variance = variance_numer / (total - 1) if total > 1 else 0.0

    return {
        "comparisons": total,
        "mean_distance": mean,
        "population_stdev": math.sqrt(population_variance),
        "sample_stdev": math.sqrt(sample_variance),
        "min_distance": min(distance for distance, _ in pairs),
        "max_distance": max(distance for distance, _ in pairs),
    }


def summarize_payload(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        "payload": str(path),
        "strategy_name": payload.get("strategy_name"),
        "all_bets": weighted_stats(payload.get("bet_block_height_distances", {})),
        "streak_bets": weighted_stats(payload.get("streak_block_height_distances", {})),
    }


def format_stats_lines(stats: dict[str, object]) -> list[str]:
    return [
        f"  comparisons      : {stats['comparisons']}",
        f"  mean distance    : {stats['mean_distance']}",
        f"  population stdev : {stats['population_stdev']}",
        f"  sample stdev     : {stats['sample_stdev']}",
        f"  min distance     : {stats['min_distance']}",
        f"  max distance     : {stats['max_distance']}",
    ]


def build_grouped_summary(summaries: list[dict[str, object]]) -> dict[str, object]:
    if not summaries:
        return {
            "all_bets_baseline": None,
            "all_bets_identical_across_payloads": True,
            "streak_types": {},
        }

    preferred_by_strategy: dict[str, dict[str, object]] = {}
    for summary in summaries:
        strategy_name = str(summary.get("strategy_name") or Path(str(summary["payload"])).stem)
        current = preferred_by_strategy.get(strategy_name)
        if current is None:
            preferred_by_strategy[strategy_name] = summary
            continue

        current_payload = str(current["payload"])
        new_payload = str(summary["payload"])
        current_is_progression = "progression_stats_" in current_payload
        new_is_progression = "progression_stats_" in new_payload

        if new_is_progression and not current_is_progression:
            preferred_by_strategy[strategy_name] = summary

    selected_summaries = [
        preferred_by_strategy[strategy_name]
        for strategy_name in sorted(preferred_by_strategy)
    ]

    first_all_bets = selected_summaries[0]["all_bets"]
    all_identical = all(summary["all_bets"] == first_all_bets for summary in selected_summaries[1:])
    streak_types = {
        str(summary.get("strategy_name") or Path(str(summary["payload"])).stem): {
            "payload": summary["payload"],
            "streak_bets": summary["streak_bets"],
            "all_bets": summary["all_bets"],
        }
        for summary in selected_summaries
    }
    return {
        "all_bets_baseline": first_all_bets if all_identical else None,
        "all_bets_identical_across_payloads": all_identical,
        "streak_types": streak_types,
    }


def print_human(grouped_summary: dict[str, object]) -> None:
    baseline = grouped_summary["all_bets_baseline"]
    if baseline is not None:
        print("All Bets:")
        for line in format_stats_lines(baseline):
            print(line)
        print()
    else:
        print("All Bets:")
        print("  shared baseline unavailable; payloads do not match exactly")
        print()

    print("Streak Types:")
    for strategy_name, details in grouped_summary["streak_types"].items():
        print(f"{strategy_name}:")
        print(f"  payload          : {details['payload']}")
        for line in format_stats_lines(details["streak_bets"]):
            print(line)
        print()


def main() -> int:
    args = build_arg_parser().parse_args()
    payloads = resolve_payloads(args.payload, args.root)
    summaries = [summarize_payload(path) for path in payloads]
    grouped_summary = build_grouped_summary(summaries)

    if args.json:
        print(json.dumps(grouped_summary, indent=2))
        return 0

    print(
        "Block-height distance summary "
        "(weighted over consecutive-bet comparisons, not raw bet counts):"
    )
    print()
    print_human(grouped_summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
