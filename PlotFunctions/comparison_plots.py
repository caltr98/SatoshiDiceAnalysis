"""
comparison_plots.py
-------------------
Visualization functions for cross-strategy and cross-wallet comparisons.
"""

from __future__ import annotations

import os
from collections import defaultdict

import numpy as np
import plotly.graph_objects as go

from .palette import (
    EQUALITY_LINE_COLOR,
    MATCH_COLOR,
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
    "line_annotation_font_size": 16,
    "height": 720,
    "width": 1400,
    "margin_top": 220,
    "margin_right": 50,
}

NET_BTC_BET_BINS = [
    (1, 10, "1-10"),
    (11, 25, "11-25"),
    (26, 50, "26-50"),
    (51, 100, "51-100"),
    (101, 250, "101-250"),
    (251, 500, "251-500"),
    (501, 1000, "501-1000"),
    (1001, 2500, "1001-2500"),
    (2501, 5000, "2501-5000"),
    (5001, 10000, "5001-10000"),
    (10001, float("inf"), "10001+"),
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


def _clean_wallet_series(total_bets, y_values):
    cleaned_bets = []
    cleaned_y_values = []
    for bets, y_value in zip(total_bets, y_values):
        if bets is None or y_value is None:
            continue
        bets_value = int(bets)
        if bets_value <= 0:
            continue
        cleaned_bets.append(bets_value)
        cleaned_y_values.append(float(y_value))
    return cleaned_bets, cleaned_y_values


def plot_strategy_winrate_comparison(strategy_results, output_dir, style=None):
    style = _style_with_overrides(style)
    strategies = list(strategy_results.keys())
    addresses = list(next(iter(strategy_results.values())).keys())
    bold_strategies = [f"<b>{get_strategy_display_name(strategy)}</b>" for strategy in strategies]

    fig = go.Figure()
    for index, address in enumerate(addresses):
        customdata = []
        for strategy in strategies:
            data = strategy_results[strategy].get(address, {})
            customdata.append([
                data.get("total_bets", 0),
                data.get("wins", 0),
                data.get("losses", 0),
            ])

        fig.add_trace(go.Bar(
            x=bold_strategies,
            y=[strategy_results[strategy].get(address, {}).get("win_rate", 0) * 100 for strategy in strategies],
            name=f"<b>{address[:8]}...</b>",
            marker_color=get_distinct_color(index),
            customdata=customdata,
            hovertemplate=(
                "%{x}<br>"
                "Win Rate: %{y:.2f}%<br>"
                "Total Bets: %{customdata[0]}<br>"
                "Wins: %{customdata[1]}<br>"
                "Losses: %{customdata[2]}"
                "<extra>" + address[:8] + "...</extra>"
            ),
        ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text="<b>Win Rate Comparison by Strategy</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Strategy</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Win Rate (%)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            range=[0, 100],
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="group",
        legend=dict(
            title="<b>Address</b>",
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    _write_plot(fig, output_dir, "strategy_winrate_comparison", style)


def plot_wallet_winrates(wallet_profiles, strategy_name, output_dir, style=None):
    records = defaultdict(lambda: {
        "wallet_ids": [],
        "win_rates": [],
        "total_bets": [],
        "wins": [],
        "losses": [],
    })
    expected_rates = {}

    for wallet_id, profile in wallet_profiles.items():
        for address, stats in profile._active_stats.items():
            total_bets = stats.total_win_loss
            if total_bets < 50:
                continue
            expected_rates[address] = stats.chance
            records[address]["wallet_ids"].append(wallet_id[:12])
            records[address]["win_rates"].append(stats.total_wins / total_bets * 100)
            records[address]["total_bets"].append(total_bets)
            records[address]["wins"].append(stats.total_wins)
            records[address]["losses"].append(stats.total_losses)

    plot_wallet_winrates_from_records(records, expected_rates, strategy_name, output_dir, style=style)


def plot_wallet_winrates_from_records(wallet_winrate_records, expected_rates, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    os.makedirs(output_dir, exist_ok=True)
    display_name = get_strategy_display_name(strategy_name)

    for address, data in sorted(wallet_winrate_records.items()):
        if not data["wallet_ids"]:
            continue

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=[f"<b>{wallet_id}</b>" for wallet_id in data["wallet_ids"]],
            y=data["win_rates"],
            marker_color=MATCH_COLOR,
            customdata=list(zip(data["total_bets"], data["wins"], data["losses"])),
            hovertemplate=(
                "Wallet: %{x}<br>"
                "Win Rate: %{y:.2f}%<br>"
                "Total Bets: %{customdata[0]}<br>"
                "Wins: %{customdata[1]}<br>"
                "Losses: %{customdata[2]}"
                "<extra></extra>"
            ),
        ))

        expected_rate = expected_rates.get(address)
        if expected_rate is not None:
            fig.add_hline(
                y=expected_rate * 100,
                line_dash="dash",
                line_color=REFERENCE_LINE_COLOR,
                annotation_text=f"<b>Expected ({expected_rate:.2%})</b>",
                annotation_font_color="black",
                annotation_font_size=20,
            )

        total_wallets = len(data["wallet_ids"])
        avg_winrate = sum(data["win_rates"]) / total_wallets if total_wallets > 0 else 0.0

        fig.update_layout(
            font=dict(size=18, color="black"),
            title=dict(
                text=f"<b>Win Rate per Wallet - {display_name} - {address[:8]}...</b>",
                font=dict(size=style["title_font_size"], color="black"),
            ),
            xaxis=dict(
                title="<b>Wallet ID</b>",
                title_font=dict(size=style["axis_title_font_size"], color="black"),
                tickfont=dict(size=20, color="black"),
                tickangle=45,
            ),
            yaxis=dict(
                title="<b>Win Rate (%)</b>",
                title_font=dict(size=style["axis_title_font_size"], color="black"),
                tickfont=dict(size=style["tick_font_size"], color="black"),
                gridcolor="lightgrey",
                range=[0, 100],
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
                f"<b>Total Wallets:</b> {total_wallets}<br>"
                f"<b>Avg Win Rate:</b> {avg_winrate:.2f}%"
            ),
            xref="paper",
            yref="paper",
            x=0.98,
            y=0.98,
            xanchor="right",
            yanchor="bottom",
            showarrow=False,
            align="right",
            font=dict(size=style["annotation_font_size"], color="black"),
            bgcolor="white",
            bordercolor="black",
            borderwidth=2,
        )

        _write_plot(fig, output_dir, f"wallet_winrates_{address}", style)


def plot_strategy_streak_outcomes(streak_outcome_results, output_dir, style=None):
    style = _style_with_overrides(style)
    strategies = list(streak_outcome_results.keys())
    addresses = list(next(iter(streak_outcome_results.values())).keys())
    bold_x_labels = []
    for address in addresses:
        bold_x_labels.append(f"<b>{address[:8]}... Profit</b>")
        bold_x_labels.append(f"<b>{address[:8]}... Loss</b>")

    fig = go.Figure()
    for index, strategy in enumerate(strategies):
        display_name = get_strategy_display_name(strategy)
        y_values = []
        customdata = []
        for address in addresses:
            data = streak_outcome_results[strategy].get(address, {})
            profit = data.get("streaks_profit", 0)
            loss = data.get("streaks_loss", 0)
            total = data.get("total_streaks", 0)
            y_values.extend([profit, loss])
            customdata.append([total, loss])
            customdata.append([total, profit])

        fig.add_trace(go.Bar(
            x=bold_x_labels,
            y=y_values,
            name=f"<b>{display_name}</b>",
            marker_color=get_distinct_color(index),
            customdata=customdata,
            hovertemplate=(
                "%{x}<br>"
                "Count: %{y}<br>"
                "Total Streaks: %{customdata[0]}<br>"
                "Other: %{customdata[1]}"
                "<extra>" + display_name + "</extra>"
            ),
        ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text="<b>Streak Outcomes by Strategy</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Address - Outcome</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=20, color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Streaks (log scale)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            type="log",
            dtick=1,
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="group",
        legend=dict(
            title="<b>Strategy</b>",
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    _write_plot(fig, output_dir, "strategy_streak_outcomes", style)


def plot_winrate_vs_strategy(general_winrates, strategy_winrates, strategy_name, addresses, output_dir, style=None):
    records = defaultdict(lambda: {
        "wallet_ids": [],
        "general": [],
        "strategy": [],
    })

    for address in addresses:
        for (wallet_id, addr), general_rate in general_winrates.items():
            if addr == address and (wallet_id, addr) in strategy_winrates:
                records[address]["wallet_ids"].append(wallet_id[:12])
                records[address]["general"].append(general_rate * 100)
                records[address]["strategy"].append(strategy_winrates[(wallet_id, addr)] * 100)

    plot_winrate_vs_strategy_from_records(records, strategy_name, output_dir, style=style)


def plot_winrate_vs_strategy_from_records(winrate_comparison, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    os.makedirs(output_dir, exist_ok=True)
    display_name = get_strategy_display_name(strategy_name)

    for index, address in enumerate(sorted(winrate_comparison.keys())):
        data = winrate_comparison[address]
        if not data["general"]:
            continue

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[0, 100],
            y=[0, 100],
            mode="lines",
            name="<b>Parity Line</b>",
            line=dict(color=EQUALITY_LINE_COLOR, dash="dash"),
        ))
        fig.add_trace(go.Scatter(
            x=data["general"],
            y=data["strategy"],
            mode="markers",
            name=f"<b>{address[:8]}...</b>",
            marker=dict(color=get_distinct_color(index), size=11),
            text=data["wallet_ids"],
            hovertemplate=(
                "Wallet: %{text}<br>"
                "General Win Rate: %{x:.2f}%<br>"
                "Strategy Win Rate: %{y:.2f}%"
                "<extra></extra>"
            ),
        ))

        avg_general = sum(data["general"]) / len(data["general"])
        avg_strategy = sum(data["strategy"]) / len(data["strategy"])

        fig.update_layout(
            font=dict(size=18, color="black"),
            title=dict(
                text=f"<b>General vs Strategy Win Rate - {display_name} - {address[:8]}...</b>",
                font=dict(size=style["title_font_size"], color="black"),
            ),
            xaxis=dict(
                title="<b>General Win Rate (%)</b>",
                title_font=dict(size=style["axis_title_font_size"], color="black"),
                tickfont=dict(size=style["tick_font_size"], color="black"),
                range=[0, 100],
                gridcolor="lightgrey",
            ),
            yaxis=dict(
                title="<b>Strategy Win Rate (%)</b>",
                title_font=dict(size=style["axis_title_font_size"], color="black"),
                tickfont=dict(size=style["tick_font_size"], color="black"),
                range=[0, 100],
                gridcolor="lightgrey",
            ),
            margin=dict(t=style["margin_top"], r=style["margin_right"]),
            plot_bgcolor="white",
            paper_bgcolor="white",
            legend=dict(
                font=dict(size=style["legend_font_size"], color="black"),
                title_font=dict(size=style["legend_title_font_size"], color="black"),
            ),
            height=style["height"],
            width=style["width"],
        )

        fig.add_annotation(
            text=(
                f"<b>Wallets:</b> {len(data['wallet_ids'])}<br>"
                f"<b>Avg General:</b> {avg_general:.2f}%<br>"
                f"<b>Avg Strategy:</b> {avg_strategy:.2f}%"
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

        _write_plot(fig, output_dir, f"{strategy_name}_{address}_general_vs_strategy", style)


def plot_wallet_profit_leaderboard_from_rows(
    leaderboard_rows,
    strategy_name,
    output_dir,
    style=None,
    total_rows=None,
):
    style = _style_with_overrides(style)
    os.makedirs(output_dir, exist_ok=True)

    if not leaderboard_rows:
        return

    display_name = get_strategy_display_name(strategy_name)
    total_rows = total_rows or len(leaderboard_rows)
    row_count = len(leaderboard_rows)
    table_font_size = max(style["text_font_size"] - 4, 14)
    row_height = max(table_font_size + 10, 26)
    figure_height = max(style["height"], 260 + (row_count + 1) * row_height)

    headers = [
        "<b>Rank</b>",
        "<b>Wallet ID</b>",
        "<b>Net BTC</b>",
        "<b>BTC Wagered</b>",
        "<b>BTC Wins</b>",
        "<b>Wagers</b>",
        "<b>Streaks</b>",
    ]
    cells = [
        [row.get("Rank", index + 1) for index, row in enumerate(leaderboard_rows)],
        [row["Wallet ID"] for row in leaderboard_rows],
        [f'{row["Net BTC"]:.8f}' for row in leaderboard_rows],
        [f'{row["BTC Wagered"]:.8f}' for row in leaderboard_rows],
        [f'{row["BTC Gained"]:.8f}' for row in leaderboard_rows],
        [row["Strategy Total Bets"] for row in leaderboard_rows],
        [row["Total Streaks"] for row in leaderboard_rows],
    ]

    fig = go.Figure(
        data=[
            go.Table(
                columnwidth=[0.6, 2.2, 1.2, 1.2, 1.2, 0.9, 0.9],
                header=dict(
                    values=headers,
                    fill_color=MATCH_COLOR,
                    font=dict(size=table_font_size, color="white"),
                    align=["center", "left", "right", "right", "right", "right", "right"],
                    height=row_height + 4,
                ),
                cells=dict(
                    values=cells,
                    fill_color="#FFFFFF",
                    font=dict(size=table_font_size, color="black"),
                    align=["center", "left", "right", "right", "right", "right", "right"],
                    height=row_height,
                ),
            )
        ]
    )

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Wallet Profit Leaderboard - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"], l=50, b=40),
        paper_bgcolor="white",
        height=figure_height,
        width=max(style["width"], 1500),
    )

    fig.add_annotation(
        text=(
            f"<b>Showing:</b> Top {row_count} wallets<br>"
            f"<b>Total Wallets With Streaks:</b> {total_rows}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.1,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, f"{strategy_name}_wallet_profit_leaderboard", style | {"height": figure_height})


def plot_net_btc_scatter_from_series(total_bets, net_btc, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    os.makedirs(output_dir, exist_ok=True)

    total_bets, net_btc = _clean_wallet_series(total_bets, net_btc)
    if not total_bets:
        return

    display_name = get_strategy_display_name(strategy_name)
    total_wallets = len(total_bets)
    median_net_btc = float(np.median(net_btc))
    mean_net_btc = float(np.mean(net_btc))

    fig = go.Figure(
        data=[
            go.Scattergl(
                x=total_bets,
                y=net_btc,
                mode="markers",
                marker=dict(
                    color=MATCH_COLOR,
                    size=5,
                    opacity=0.28,
                ),
                hovertemplate=(
                    "Strategy Bets: %{x}<br>"
                    "Net BTC: %{y:.8f}"
                    "<extra></extra>"
                ),
            )
        ]
    )

    fig.add_hline(
        y=0,
        line_dash="dash",
        line_color=REFERENCE_LINE_COLOR,
    )

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Net BTC vs Strategy Bets - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Strategy Total Bets (log scale)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            type="log",
            gridcolor="lightgrey",
        ),
        yaxis=dict(
            title="<b>Net BTC</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            zeroline=True,
            zerolinecolor=REFERENCE_LINE_COLOR,
            zerolinewidth=2,
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        height=style["height"],
        width=style["width"],
        showlegend=False,
    )

    fig.add_annotation(
        text=(
            f"<b>Wallets With Streaks:</b> {total_wallets:,}<br>"
            f"<b>Median Net BTC:</b> {median_net_btc:.8f}<br>"
            f"<b>Mean Net BTC:</b> {mean_net_btc:.8f}"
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

    _write_plot(fig, output_dir, f"{strategy_name}_net_btc_scatter", style)


def plot_net_btc_binned_summary_from_series(total_bets, net_btc, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    os.makedirs(output_dir, exist_ok=True)

    total_bets, net_btc = _clean_wallet_series(total_bets, net_btc)
    if not total_bets:
        return

    display_name = get_strategy_display_name(strategy_name)
    bucket_values = defaultdict(list)
    for bets, y_value in zip(total_bets, net_btc):
        for low, high, label in NET_BTC_BET_BINS:
            if low <= bets <= high:
                bucket_values[label].append(y_value)
                break

    labels = []
    medians = []
    upper_errors = []
    lower_errors = []
    counts = []
    customdata = []

    for _, _, label in NET_BTC_BET_BINS:
        values = bucket_values.get(label, [])
        if not values:
            continue
        values_array = np.array(values, dtype=float)
        median = float(np.median(values_array))
        q1 = float(np.percentile(values_array, 25))
        q3 = float(np.percentile(values_array, 75))
        labels.append(f"<b>{label}</b>")
        medians.append(median)
        upper_errors.append(max(q3 - median, 0.0))
        lower_errors.append(max(median - q1, 0.0))
        counts.append(len(values))
        customdata.append([q1, q3, len(values)])

    if not labels:
        return

    fig = go.Figure(
        data=[
            go.Scatter(
                x=labels,
                y=medians,
                mode="lines+markers+text",
                marker=dict(color=MATCH_COLOR, size=11),
                line=dict(color=MATCH_COLOR, width=3),
                text=[f"<b>n={count:,}</b>" for count in counts],
                textposition="top center",
                textfont=dict(size=max(style["text_font_size"] - 4, 14), color="black"),
                error_y=dict(
                    type="data",
                    array=upper_errors,
                    arrayminus=lower_errors,
                    symmetric=False,
                    visible=True,
                    color="black",
                    thickness=2,
                    width=5,
                ),
                customdata=customdata,
                hovertemplate=(
                    "Bet Bin: %{x}<br>"
                    "Median Net BTC: %{y:.8f}<br>"
                    "Q1: %{customdata[0]:.8f}<br>"
                    "Q3: %{customdata[1]:.8f}<br>"
                    "Wallets: %{customdata[2]:,}"
                    "<extra></extra>"
                ),
            )
        ]
    )

    fig.add_hline(
        y=0,
        line_dash="dash",
        line_color=REFERENCE_LINE_COLOR,
    )

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Net BTC by Bet-Count Bin - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Strategy Total Bets Bin</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Median Net BTC</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            zeroline=True,
            zerolinecolor=REFERENCE_LINE_COLOR,
            zerolinewidth=2,
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        height=style["height"],
        width=style["width"],
        showlegend=False,
    )

    fig.add_annotation(
        text="<b>Error bars show the interquartile range (Q1-Q3)</b>",
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.12,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, f"{strategy_name}_net_btc_binned_summary", style)
