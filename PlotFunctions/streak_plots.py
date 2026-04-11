"""
streak_plots.py
---------------
Visualization functions for streak-based analysis.
"""

from __future__ import annotations

import os
import statistics
from collections import Counter, defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.backends.backend_pdf as pdf_backend
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go
import seaborn as sns

from .palette import (
    LOSS_COLOR,
    MATCH_COLOR,
    MISMATCH_COLOR,
    PROFIT_COLOR,
    get_strategy_display_name,
    REFERENCE_LINE_COLOR,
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

STREAK_LENGTH_BUCKETS = [
    (6, 6, "6"),
    (7, 7, "7"),
    (8, 8, "8"),
    (9, 9, "9"),
    (10, 10, "10"),
    (11, 15, "11-15"),
    (16, 20, "16-20"),
    (21, 30, "21-30"),
    (31, 50, "31-50"),
    (51, 100, "51-100"),
    (101, 150, "101-150"),
    (151, 200, "151-200"),
    (201, float("inf"), ">200"),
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


def _bucket_streak_lengths(length_counts):
    counts = {label: 0 for _, _, label in STREAK_LENGTH_BUCKETS}
    for length, occurrences in length_counts.items():
        for min_value, max_value, label in STREAK_LENGTH_BUCKETS:
            if min_value <= length <= max_value:
                counts[label] += occurrences
                break
    return counts


def plot_streak_length_histogram(wallet_profiles, strategy_name, output_dir, style=None):
    length_counts = defaultdict(Counter)
    for profile in wallet_profiles.values():
        for dice_address, stats in profile._active_stats.items():
            if not hasattr(stats, "streak_history"):
                continue
            length_counts[dice_address].update(len(streak) for streak in stats.streak_history)

    plot_aggregated_streak_length_histogram_from_counts(length_counts, strategy_name, output_dir, style=style)


def plot_streak_length_histogram_from_counts(length_counts, strategy_name, output_dir, style=None):
    plot_aggregated_streak_length_histogram_from_counts(length_counts, strategy_name, output_dir, style=style)


def plot_aggregated_streak_length_histogram_from_counts(length_counts, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    aggregated_counts = Counter()
    for counter in length_counts.values():
        aggregated_counts.update(counter)
    if not aggregated_counts:
        return

    total_streaks = sum(aggregated_counts.values())
    avg_length = (
        sum(length * count for length, count in aggregated_counts.items()) / total_streaks
        if total_streaks > 0 else 0.0
    )
    max_length = max(aggregated_counts.keys())
    binned_counts = _bucket_streak_lengths(aggregated_counts)

    x_labels = list(binned_counts.keys())
    y_values = list(binned_counts.values())

    fig = go.Figure(go.Bar(
        x=[f"<b>{label}</b>" for label in x_labels],
        y=y_values,
        text=[f"<b>{value}</b>" if value > 0 else "" for value in y_values],
        textposition="outside",
        textfont=dict(size=20, color="black"),
        marker_color=MATCH_COLOR,
        hovertemplate="<b>Streak Length: %{x}</b><br><b>Count:</b> %{y}<extra></extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>{display_name} - Streak Length Distribution</b><br><b>All SatoshiDice Addresses</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Streak Length (number of bets)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Streaks</b>",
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

    fig.add_annotation(
        text=(
            f"<b>Total Streaks:</b> {total_streaks}<br>"
            f"<b>Avg Streak Length:</b> {avg_length:.2f}<br>"
            f"<b>Max Streak Length:</b> {max_length}"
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

    _write_plot(fig, output_dir, "aggregated_streak_length_histogram", style)


def plot_streaks_outcome_summary(wallet_profiles, strategy_name, output_dir, style=None):
    outcome_counts = defaultdict(Counter)
    for profile in wallet_profiles.values():
        for address, stats in profile.streak_stats.items():
            outcome_counts[address]["ended_win"] += stats.streaks_ended_with_win
            outcome_counts[address]["ended_loss"] += stats.streaks_ended_with_loss
            outcome_counts[address]["profit"] += stats.streaks_with_profit
            outcome_counts[address]["loss"] += stats.streaks_with_loss

    plot_aggregated_streaks_outcome_summary_from_counts(outcome_counts, strategy_name, output_dir, style=style)


def plot_streaks_outcome_summary_from_counts(outcome_counts, strategy_name, output_dir, style=None):
    plot_aggregated_streaks_outcome_summary_from_counts(outcome_counts, strategy_name, output_dir, style=style)


def plot_aggregated_streaks_outcome_summary_from_counts(outcome_counts, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    aggregated = Counter()
    for counts in outcome_counts.values():
        aggregated.update(counts)
    if not aggregated:
        return

    labels = ["<b>Ended Win</b>", "<b>Ended Loss</b>", "<b>Net Profit</b>", "<b>Net Loss</b>"]
    values = [
        aggregated.get("ended_win", 0),
        aggregated.get("ended_loss", 0),
        aggregated.get("profit", 0),
        aggregated.get("loss", 0),
    ]

    fig = go.Figure(go.Bar(
        x=labels,
        y=values,
        marker_color=[MATCH_COLOR, MISMATCH_COLOR, PROFIT_COLOR, LOSS_COLOR],
        text=[f"<b>{value}</b>" if value > 0 else "" for value in values],
        textposition="outside",
        textfont=dict(size=style["text_font_size"], color="black"),
        hovertemplate="%{x}<br>Count: %{y}<extra></extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Streak Outcome Summary - {display_name}</b><br><b>All SatoshiDice Addresses</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Outcome</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Streaks</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        plot_bgcolor="white",
        paper_bgcolor="white",
        showlegend=False,
        height=style["height"],
        width=style["width"],
    )

    _write_plot(fig, output_dir, "aggregated_streaks_outcome_summary", style)


def plot_global_avg_streak_profit_loss(wallet_profiles, strategy_name, output_dir, style=None):
    profits = []
    losses = []

    for profile in wallet_profiles.values():
        for stats in profile._active_stats.values():
            if not hasattr(stats, "streak_history"):
                continue
            for streak in stats.streak_history:
                profit = stats.calculate_streak_profit(streak)
                if profit > 0:
                    profits.append(profit)
                elif profit < 0:
                    losses.append(abs(profit))

    plot_global_avg_streak_profit_loss_from_samples(profits, losses, strategy_name, output_dir, style=style)


def plot_global_avg_streak_profit_loss_from_samples(profit_samples, loss_samples, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    avg_profit = statistics.mean(profit_samples) if profit_samples else 0.0
    avg_loss = statistics.mean(loss_samples) if loss_samples else 0.0
    std_profit = statistics.stdev(profit_samples) if len(profit_samples) >= 2 else 0.0
    std_loss = statistics.stdev(loss_samples) if len(loss_samples) >= 2 else 0.0

    fig = go.Figure(data=[
        go.Bar(
            name="<b>Global Avg Profit</b>",
            x=["<b>Winning Streaks</b>"],
            y=[avg_profit],
            marker_color=PROFIT_COLOR,
            text=[f"<b>+{avg_profit:.6f} BTC</b>"],
            textfont=dict(size=20, color="white"),
            textposition="auto",
            error_y=dict(
                type="data",
                array=[std_profit],
                arrayminus=[0],
                symmetric=False,
                visible=True,
                color="black",
                thickness=2.5,
            ),
        ),
        go.Bar(
            name="<b>Global Avg Loss</b>",
            x=["<b>Losing Streaks</b>"],
            y=[-avg_loss],
            marker_color=LOSS_COLOR,
            text=[f"<b>-{avg_loss:.6f} BTC</b>"],
            textfont=dict(size=20, color="white"),
            textposition="auto",
            error_y=dict(
                type="data",
                array=[0],
                arrayminus=[std_loss],
                symmetric=False,
                visible=True,
                color="black",
                thickness=2.5,
            ),
        ),
    ])

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>{display_name}: Global Average Streak yielding Profit vs. Loss</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Amount (BTC)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        plot_bgcolor="white",
        paper_bgcolor="white",
        showlegend=False,
        hovermode="x",
        height=style["height"],
        width=style["width"],
        annotations=[
            dict(
                x="<b>Winning Streaks</b>",
                y=avg_profit,
                text=f"<b>sigma = {std_profit:.6f} BTC</b>",
                showarrow=False,
                yanchor="bottom",
                yshift=30,
                font=dict(size=20, color=PROFIT_COLOR),
            ),
            dict(
                x="<b>Losing Streaks</b>",
                y=-avg_loss,
                text=f"<b>sigma = {std_loss:.6f} BTC</b>",
                showarrow=False,
                yanchor="top",
                yshift=-30,
                font=dict(size=20, color=LOSS_COLOR),
            ),
            dict(
                x=0.5,
                y=1.05,
                xref="paper",
                yref="paper",
                showarrow=False,
                text="<b>Error bars represent Standard Deviation (Volatility)</b>",
                font=dict(size=18, color="gray"),
            ),
        ],
    )

    _write_plot(fig, output_dir, f"{strategy_name}_global_avg_profit_loss", style)


def plot_streak_gain_boxplot(wallet_profiles, strategy_name, output_dir, style=None):
    profits = []
    losses = []

    for profile in wallet_profiles.values():
        for stats in profile.streak_stats.values():
            for streak in stats.streak_history:
                profit = stats.calculate_streak_profit(streak)
                if profit > 0:
                    profits.append(profit)
                elif profit < 0:
                    losses.append(profit)

    plot_streak_gain_boxplot_from_samples(profits, losses, strategy_name, output_dir, style=style)


def plot_streak_gain_boxplot_from_samples(profit_samples, loss_samples, strategy_name, output_dir, style=None):
    del style
    sns.set_style("whitegrid")
    display_name = get_strategy_display_name(strategy_name)

    loss_values = [-abs(value) for value in loss_samples]
    profit_mean = float(np.mean(profit_samples)) if profit_samples else 0.0
    loss_mean = float(np.mean(loss_values)) if loss_values else 0.0
    profit_median = float(np.median(profit_samples)) if profit_samples else 0.0
    loss_median = float(np.median(loss_values)) if loss_values else 0.0
    profit_std = np.std(profit_samples, ddof=1) if len(profit_samples) > 1 else 0
    loss_std = np.std(loss_values, ddof=1) if len(loss_values) > 1 else 0
    meanprops = {
        "marker": "D",
        "markerfacecolor": REFERENCE_LINE_COLOR,
        "markeredgecolor": "black",
        "markersize": 8,
    }

    fig, (ax_profit, ax_loss) = plt.subplots(1, 2, figsize=(16, 8), facecolor="white")
    ax_profit.set_facecolor("white")
    ax_loss.set_facecolor("white")

    sns.boxplot(y=profit_samples, ax=ax_profit, color=PROFIT_COLOR, showmeans=True, meanprops=meanprops)
    ax_profit.set_yscale("symlog", linthresh=0.01)
    ax_profit.set_title(
        (
            f"Profitable Streaks (n={len(profit_samples):,})\n"
            f"median = {profit_median:.8f} BTC, mu = {profit_mean:.8f} BTC, sigma = {profit_std:.8f} BTC"
        ),
        fontsize=13,
    )
    ax_profit.set_ylabel("Net BTC Gain per Streak", fontsize=12)

    sns.boxplot(y=loss_values, ax=ax_loss, color=LOSS_COLOR, showmeans=True, meanprops=meanprops)
    ax_loss.set_yscale("symlog", linthresh=0.01)
    ax_loss.set_title(
        (
            f"Losing Streaks (n={len(loss_values):,})\n"
            f"median = {loss_median:.8f} BTC, mu = {loss_mean:.8f} BTC, sigma = {loss_std:.8f} BTC"
        ),
        fontsize=13,
    )
    ax_loss.set_ylabel("Net BTC Loss per Streak", fontsize=12)

    plt.suptitle(f"{display_name} - Streak Gain Distribution", fontsize=18, fontweight="bold")
    plt.tight_layout()

    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, f"{strategy_name}_streak_gain_boxplot.pdf")
    with pdf_backend.PdfPages(out_path) as pdf:
        pdf.savefig(fig, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
