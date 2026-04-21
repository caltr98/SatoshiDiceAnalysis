"""
bet_plots.py
------------
Visualization functions for bet amount analysis.
"""

from __future__ import annotations

import os
from collections import Counter, defaultdict

import numpy as np
import plotly.graph_objects as go

from .palette import (
    MATCH_COLOR,
    MISMATCH_COLOR,
    REFERENCE_LINE_COLOR,
    get_distinct_color,
    get_strategy_display_name,
)


PLOT_STYLE_DEFAULTS = {
    "title_font_size": 28,
    "axis_title_font_size": 28,
    "tick_font_size": 24,
    "legend_font_size": 24,
    "legend_title_font_size": 24,
    "annotation_font_size": 24,
    "text_font_size": 24,
    "height": 720,
    "width": 1400,
    "margin_top": 220,
    "margin_right": 50,
}

BASE_BET_BUCKETS = [
    (0.0, 0.001, "0-0.001"),
    (0.001, 0.005, "0.001-0.005"),
    (0.005, 0.01, "0.005-0.01"),
    (0.01, 0.05, "0.01-0.05"),
    (0.05, 0.1, "0.05-0.1"),
    (0.1, 0.5, "0.1-0.5"),
    (0.5, 1.0, "0.5-1.0"),
    (1.0, float("inf"), ">1.0"),
]


def _style_with_overrides(style=None):
    merged = dict(PLOT_STYLE_DEFAULTS)
    if style:
        merged.update(style)
    return merged


def _write_plot(fig, output_dir, base_name, style):
    os.makedirs(output_dir, exist_ok=True)
    html_path = os.path.join(output_dir, f"{base_name}.html")
    pdf_path = os.path.join(output_dir, f"{base_name}.pdf")
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=max(style["width"], 1600), height=max(style["height"], 900))


def _get_bucket_label(amount):
    for low, high, label in BASE_BET_BUCKETS:
        if low <= amount < high:
            return label
    return ">1.0"


def plot_base_bet_amount_histogram(wallet_profiles, strategy_name, output_dir, style=None):
    buckets = defaultdict(Counter)
    for profile in wallet_profiles.values():
        for address, stats in profile.streak_stats.items():
            if stats.base_bet_amounts:
                buckets[address].update(stats.base_bet_amounts)

    plot_aggregated_base_bet_amount_histogram_from_counts(buckets, strategy_name, output_dir, style=style)


def plot_base_bet_amount_histogram_from_counts(base_bet_buckets, strategy_name, output_dir, style=None):
    plot_aggregated_base_bet_amount_histogram_from_counts(base_bet_buckets, strategy_name, output_dir, style=style)


def plot_aggregated_base_bet_amount_histogram_from_counts(base_bet_buckets, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    os.makedirs(output_dir, exist_ok=True)
    display_name = get_strategy_display_name(strategy_name)

    if not base_bet_buckets:
        return

    aggregated_counter = Counter()
    for counter in base_bet_buckets.values():
        aggregated_counter.update(counter)

    binned = Counter()
    for amount, count in aggregated_counter.items():
        binned[_get_bucket_label(amount)] += count

    labels = [bucket[2] for bucket in BASE_BET_BUCKETS]
    counts = [binned.get(label, 0) for label in labels]
    total_streak_base_bets = sum(counts)
    percentages = [
        (count / total_streak_base_bets * 100) if total_streak_base_bets else 0.0
        for count in counts
    ]
    text_labels = [
        f"<b>{count} ({percentage:.2f}%)</b>" if count > 0 else ""
        for count, percentage in zip(counts, percentages)
    ]

    fig = go.Figure(go.Bar(
        x=[f"<b>{label}</b>" for label in labels],
        y=counts,
        marker_color=MATCH_COLOR,
        text=text_labels,
        textposition="outside",
        textfont=dict(size=style["text_font_size"], color="black"),
        customdata=percentages,
        hovertemplate=(
            "Base Bet: %{x} BTC<br>"
            "Count: %{y}<br>"
            "Share of Streaks: %{customdata:.2f}%"
            "<extra></extra>"
        ),
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Base Bet Amount Distribution - {display_name}</b><br><b>All SatoshiDice Addresses</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Base Bet Amount (BTC)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=20, color="black"),
        ),
        yaxis=dict(
            title="<b>Count (log scale)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            type="log",
            gridcolor="lightgrey",
            dtick=1,
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        showlegend=False,
        height=style["height"],
        width=style["width"],
    )

    _write_plot(fig, output_dir, "aggregated_base_bet_histogram", style)


def plot_binomial_bet_graph(wallet_id, strategy_name, dice_address, results, path):
    n = results.total_win_loss
    simulated = np.random.default_rng().binomial(n, p=results.chance, size=1000)
    display_name = get_strategy_display_name(strategy_name)

    fig = go.Figure(data=[go.Histogram(
        x=simulated,
        marker_color=MATCH_COLOR,
        opacity=0.8,
        hovertemplate="<b>Wins: %{x}</b><br>Frequency: %{y}<extra></extra>",
    )])

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Simulated Binomial Distribution on {dice_address}<br>(n={n}, p={results.chance})</b>",
            font=dict(size=28, color="black"),
        ),
        xaxis=dict(
            title="<b>Number of Wins</b>",
            title_font=dict(size=28, color="black"),
            tickfont=dict(size=24, color="black"),
        ),
        yaxis=dict(
            title="<b>Frequency</b>",
            title_font=dict(size=28, color="black"),
            tickfont=dict(size=24, color="black"),
            gridcolor="lightgrey",
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor="white",
        paper_bgcolor="white",
        height=600,
    )

    fig.add_vline(
        x=results.total_wins,
        line_color=REFERENCE_LINE_COLOR,
        line_dash="dash",
        line_width=3,
        annotation_text=(
            f"<b>Wins for Wallet : {wallet_id} using {display_name}</b><br>"
            f"<b>Wins : {results.total_wins} out of {n} Bets</b>"
        ),
        annotation_font=dict(size=20, color=REFERENCE_LINE_COLOR),
        annotation_position="top right",
    )

    html_path = path
    pdf_path = path.replace(".html", ".pdf")
    os.makedirs(os.path.dirname(html_path), exist_ok=True)
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)


def plot_fee_match_mismatch_histogram(match_fees, mismatch_fees, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    os.makedirs(output_dir, exist_ok=True)
    display_name = get_strategy_display_name(strategy_name)

    def get_bucket_label(fee, buckets):
        for low, high, label in buckets:
            if low <= fee < high:
                return label
        return ">0.005"

    buckets = [
        (0.0, 0.0005, "0-0.0005"),
        (0.0005, 0.001, "0.0005-0.001"),
        (0.001, 0.0015, "0.001-0.0015"),
        (0.0015, 0.002, "0.0015-0.002"),
        (0.002, 0.003, "0.002-0.003"),
        (0.003, 0.004, "0.003-0.004"),
        (0.004, 0.005, "0.004-0.005"),
        (0.005, float("inf"), ">0.005"),
    ]

    match_buckets = defaultdict(int)
    mismatch_buckets = defaultdict(int)
    for fee, count in match_fees.items():
        match_buckets[get_bucket_label(fee, buckets)] += count
    for fee, count in mismatch_fees.items():
        mismatch_buckets[get_bucket_label(fee, buckets)] += count

    labels = [bucket[2] for bucket in buckets]
    bold_labels = [f"<b>{label}</b>" for label in labels]
    match_counts = [match_buckets.get(label, 0) for label in labels]
    mismatch_counts = [mismatch_buckets.get(label, 0) for label in labels]
    total_matches = sum(match_fees.values())
    total_mismatches = sum(mismatch_fees.values())
    total = total_matches + total_mismatches

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=bold_labels,
        y=match_counts,
        name="<b>Match</b>",
        marker_color=MATCH_COLOR,
        opacity=1.0,
        hovertemplate="Fee: %{x} BTC<br>Count: %{y}<extra>Match</extra>",
    ))
    fig.add_trace(go.Bar(
        x=bold_labels,
        y=mismatch_counts,
        name="<b>Mismatch</b>",
        marker_color=MISMATCH_COLOR,
        opacity=1.0,
        hovertemplate="Fee: %{x} BTC<br>Count: %{y}<extra>Mismatch</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Fee Distribution - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Fee Amount (BTC)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=20, color="black"),
        ),
        yaxis=dict(
            title="<b>Count (log scale)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            type="log",
            gridcolor="lightgrey",
            dtick=1,
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="overlay",
        legend=dict(
            title="<b>Type</b>",
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>Total Bets:</b> {total}<br>"
            f"<b>Matched:</b> {total_matches}<br>"
            f"<b>Mismatched:</b> {total_mismatches}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.15,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, "fee_histogram", style)
