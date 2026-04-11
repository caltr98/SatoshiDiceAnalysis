#!/usr/bin/env python3
"""Build plots for wager_events same-day key validation fields."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sqlite3
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PlotFunctions.validation_plots import (
    plot_same_day_fee_histogram,
    plot_same_day_key_status_by_date,
    plot_same_day_key_summary,
    plot_switch_window_comparison,
)


DISPUTED_SWITCH_START = "2013-01-01"
DISPUTED_SWITCH_END_EXCLUSIVE = "2013-01-04"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate same-day key validation plots from wager_events."
    )
    parser.add_argument(
        "--db",
        default=str(PROJECT_ROOT / "my_wallet_data.db"),
        help="Path to the SQLite DB. Defaults to SatoshiDiceAnalysis/my_wallet_data.db.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(PROJECT_ROOT / "Analysis_Results" / "Global_Results" / "Validation"),
        help="Directory where the validation HTML plots will be written.",
    )
    parser.add_argument("--title-font-size", type=int, default=26)
    parser.add_argument("--axis-title-font-size", type=int, default=22)
    parser.add_argument("--tick-font-size", type=int, default=18)
    parser.add_argument("--legend-font-size", type=int, default=16)
    parser.add_argument("--legend-title-font-size", type=int, default=18)
    parser.add_argument("--annotation-font-size", type=int, default=18)
    parser.add_argument("--text-font-size", type=int, default=18)
    parser.add_argument("--height", type=int, default=760)
    parser.add_argument("--width", type=int, default=1280)
    return parser


def _style_from_args(args):
    return {
        "title_font_size": args.title_font_size,
        "axis_title_font_size": args.axis_title_font_size,
        "tick_font_size": args.tick_font_size,
        "legend_font_size": args.legend_font_size,
        "legend_title_font_size": args.legend_title_font_size,
        "annotation_font_size": args.annotation_font_size,
        "text_font_size": args.text_font_size,
        "height": args.height,
        "width": args.width,
    }


def _empty_status():
    return {"match": 0, "mismatch": 0, "missing": 0}


def _status_bucket(value):
    if value is None:
        return "missing"
    return "match" if int(value) == 1 else "mismatch"


def _algorithm_where_clause(algorithm_number):
    if algorithm_number == 1:
        return "bet_date < '2013-01-04'"
    if algorithm_number == 2:
        return "bet_date >= '2013-01-01'"
    raise ValueError(f"Unsupported algorithm number: {algorithm_number}")


def _collect_algorithm_daily(conn, algorithm_number):
    flag_col = f"algo{algorithm_number}_is_same_day_key"
    where_clause = _algorithm_where_clause(algorithm_number)
    rows = conn.execute(
        f"""
        SELECT
            SUBSTR(bet_date, 1, 10) AS day_key,
            SUM(CASE WHEN {flag_col} = 1 THEN 1 ELSE 0 END) AS match_count,
            SUM(CASE WHEN {flag_col} = 0 THEN 1 ELSE 0 END) AS mismatch_count,
            SUM(CASE WHEN {flag_col} IS NULL THEN 1 ELSE 0 END) AS missing_count
        FROM wager_events
        WHERE {where_clause}
        GROUP BY day_key
        ORDER BY day_key ASC
        """
    ).fetchall()

    stats = defaultdict(_empty_status)
    for day_key, match_count, mismatch_count, missing_count in rows:
        stats[day_key]["match"] += match_count or 0
        stats[day_key]["mismatch"] += mismatch_count or 0
        stats[day_key]["missing"] += missing_count or 0
    return dict(stats)


def _collect_algorithm_summary(conn, algorithm_number):
    flag_col = f"algo{algorithm_number}_is_same_day_key"
    where_clause = _algorithm_where_clause(algorithm_number)
    computable, match_count, mismatch_count, missing_count = conn.execute(
        f"""
        SELECT
            SUM(CASE WHEN {flag_col} IS NOT NULL THEN 1 ELSE 0 END) AS computable,
            SUM(CASE WHEN {flag_col} = 1 THEN 1 ELSE 0 END) AS match_count,
            SUM(CASE WHEN {flag_col} = 0 THEN 1 ELSE 0 END) AS mismatch_count,
            SUM(CASE WHEN {flag_col} IS NULL THEN 1 ELSE 0 END) AS missing_count
        FROM wager_events
        WHERE {where_clause}
        """
    ).fetchone()
    return {
        "algorithm": f"Algo {algorithm_number}",
        "computable": computable or 0,
        "match": match_count or 0,
        "mismatch": mismatch_count or 0,
        "missing": missing_count or 0,
    }


def _collect_switch_window_rows(conn):
    rows = []
    for algorithm_number in (1, 2):
        flag_col = f"algo{algorithm_number}_is_same_day_key"
        for day_key, match_count, mismatch_count, missing_count in conn.execute(
            f"""
            SELECT
                SUBSTR(bet_date, 1, 10) AS day_key,
                SUM(CASE WHEN {flag_col} = 1 THEN 1 ELSE 0 END) AS match_count,
                SUM(CASE WHEN {flag_col} = 0 THEN 1 ELSE 0 END) AS mismatch_count,
                SUM(CASE WHEN {flag_col} IS NULL THEN 1 ELSE 0 END) AS missing_count
            FROM wager_events
            WHERE bet_date >= ?
              AND bet_date < ?
            GROUP BY day_key
            ORDER BY day_key ASC
            """,
            (DISPUTED_SWITCH_START, DISPUTED_SWITCH_END_EXCLUSIVE),
        ):
            rows.append(
                {
                    "date": day_key,
                    "algorithm": f"Algo {algorithm_number}",
                    "match": match_count or 0,
                    "mismatch": mismatch_count or 0,
                    "missing": missing_count or 0,
                }
            )
    return rows


def _collect_algorithm_fee_counts(conn, algorithm_number):
    flag_col = f"algo{algorithm_number}_is_same_day_key"
    where_clause = _algorithm_where_clause(algorithm_number)
    status_fee_counts = {
        "match": Counter(),
        "mismatch": Counter(),
        "missing": Counter(),
    }

    rows = conn.execute(
        f"""
        SELECT
            fee_amount,
            {flag_col},
            COUNT(*) AS wager_count
        FROM wager_events
        WHERE {where_clause}
          AND fee_amount IS NOT NULL
          AND fee_amount >= 0
        GROUP BY fee_amount, {flag_col}
        """
    ).fetchall()

    for fee_amount, flag_value, wager_count in rows:
        bucket = _status_bucket(flag_value)
        status_fee_counts[bucket][float(fee_amount or 0.0)] += wager_count or 0

    return status_fee_counts


def main() -> int:
    args = build_arg_parser().parse_args()
    style = _style_from_args(args)

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(args.db)
    try:
        print("Collecting Algo 1 daily same-day stats...", flush=True)
        algo1_daily = _collect_algorithm_daily(conn, 1)
        print("Collecting Algo 2 daily same-day stats...", flush=True)
        algo2_daily = _collect_algorithm_daily(conn, 2)
        print("Collecting same-day summary totals...", flush=True)
        summary_rows = [
            _collect_algorithm_summary(conn, 1),
            _collect_algorithm_summary(conn, 2),
        ]
        print("Collecting Algo 1 fee buckets...", flush=True)
        algo1_fee_counts = _collect_algorithm_fee_counts(conn, 1)
        print("Collecting Algo 2 fee buckets...", flush=True)
        algo2_fee_counts = _collect_algorithm_fee_counts(conn, 2)
        print("Collecting disputed switch-window comparison...", flush=True)
        switch_window_rows = _collect_switch_window_rows(conn)
    finally:
        conn.close()

    print("Writing Algo 1 validation plot...", flush=True)
    plot_same_day_key_status_by_date(
        algo1_daily,
        "Algo 1 (txid)",
        str(output_dir),
        "algo1_same_day_key_status_by_date.html",
        style=style,
    )
    print("Writing Algo 2 validation plot...", flush=True)
    plot_same_day_key_status_by_date(
        algo2_daily,
        "Algo 2 (txid:vout)",
        str(output_dir),
        "algo2_same_day_key_status_by_date.html",
        style=style,
    )
    print("Writing same-day summary plot...", flush=True)
    plot_same_day_key_summary(
        summary_rows,
        str(output_dir),
        style=style,
    )
    print("Writing Algo 1 fee histogram...", flush=True)
    plot_same_day_fee_histogram(
        algo1_fee_counts,
        "Algo 1 (txid)",
        str(output_dir),
        "algo1_same_day_fee_histogram.html",
        style=style,
    )
    print("Writing Algo 2 fee histogram...", flush=True)
    plot_same_day_fee_histogram(
        algo2_fee_counts,
        "Algo 2 (txid:vout)",
        str(output_dir),
        "algo2_same_day_fee_histogram.html",
        style=style,
    )
    print("Writing disputed-window comparison plot...", flush=True)
    plot_switch_window_comparison(
        switch_window_rows,
        str(output_dir),
        style=style,
    )

    print(f"Validation plots written to '{output_dir}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
