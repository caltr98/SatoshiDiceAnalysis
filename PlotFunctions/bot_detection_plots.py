"""
bot_detection_plots.py
----------------------
Visualization functions for bot detection analysis.
"""

from __future__ import annotations

import math
import os
from collections import Counter

import plotly.graph_objects as go

from .palette import (
    BOT_COLOR,
    HUMAN_COLOR,
    MATCH_COLOR,
    MISMATCH_COLOR,
    MISSING_COLOR,
    NODE_HIGHLIGHT_COLOR,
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
    "height": 600,
    "width": 1280,
    "margin_top": 200,
    "margin_right": 50,
}

ADDRESS_CHANGE_BINS = (
    "0",
    "1",
    "2",
    "3-5",
    "6-10",
    "11-25",
    "26-50",
    "51-100",
    "101+",
)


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


def _filter_exact_counter_series(raw_counts, lower_cutoff=None, upper_cutoff=None, min_value=None):
    filtered = {}
    for raw_key, raw_value in raw_counts.items():
        key = int(raw_key)
        value = int(raw_value)
        if value <= 0:
            continue
        if min_value is not None and key < min_value:
            continue
        if lower_cutoff is not None and key < lower_cutoff:
            continue
        if upper_cutoff is not None and key > upper_cutoff:
            continue
        filtered[key] = value
    return filtered


def _numeric_axis_settings(sorted_values):
    if not sorted_values:
        return {}

    x_min = min(sorted_values)
    x_max = max(sorted_values)
    span = max(x_max - x_min, 1)
    if span <= 20:
        dtick = 1
    elif span <= 50:
        dtick = 2
    elif span <= 100:
        dtick = 5
    elif span <= 200:
        dtick = 10
    elif span <= 500:
        dtick = 20
    else:
        dtick = 50

    tick0 = (x_min // dtick) * dtick
    return {
        "type": "linear",
        "tickmode": "linear",
        "tick0": tick0,
        "dtick": dtick,
        "range": [max(x_min - 1, 0), x_max + 1],
    }


def _cumulative_leq_series(raw_counts, min_value=0):
    filtered = _filter_exact_counter_series(raw_counts, min_value=min_value)
    thresholds = sorted(filtered)
    running_total = 0
    values = []
    for threshold in thresholds:
        running_total += filtered[threshold]
        values.append(running_total)
    return thresholds, values


def _cumulative_geq_series(raw_counts, min_value=2):
    filtered = _filter_exact_counter_series(raw_counts, min_value=min_value)
    thresholds = sorted(filtered)
    running_total = sum(filtered.values())
    values = []
    for threshold in thresholds:
        values.append(running_total)
        running_total -= filtered[threshold]
    return thresholds, values


def _run_length_summary(raw_counts, min_value=2):
    filtered = _filter_exact_counter_series(raw_counts, min_value=min_value)
    run_sequences = sum(filtered.values())
    bets_in_runs = sum(length * count for length, count in filtered.items())
    zero_distance_pairs = sum((length - 1) * count for length, count in filtered.items())
    return {
        "run_sequences": run_sequences,
        "bets_in_runs": bets_in_runs,
        "zero_distance_pairs": zero_distance_pairs,
    }


def _bucket_counter_series(raw_counts, lower_cutoff=None, upper_cutoff=None, custom_bins=None, overflow="drop"):
    counts = {int(key): int(value) for key, value in raw_counts.items() if int(value) > 0}
    if not counts:
        return [], []

    overflow = overflow.lower()
    if overflow not in {"drop", "separate", "clip"}:
        raise ValueError("overflow must be one of: drop, separate, clip")

    if custom_bins:
        normalized_bins = []
        for entry in custom_bins:
            if len(entry) == 2:
                low, high = entry
                label = None
            elif len(entry) == 3:
                low, high, label = entry
            else:
                raise ValueError("custom_bins entries must be (low, high) or (low, high, label)")
            low = int(low)
            high = int(high)
            normalized_bins.append((low, high, label or f"{low}-{high}"))

        labels = [label for _, _, label in normalized_bins]
        values = [0] * len(normalized_bins)
        underflow = 0
        overflow_count = 0

        for length, count in sorted(counts.items()):
            if lower_cutoff is not None and length < lower_cutoff:
                if overflow == "clip":
                    values[0] += count
                elif overflow == "separate":
                    underflow += count
                continue
            if upper_cutoff is not None and length > upper_cutoff:
                if overflow == "clip":
                    values[-1] += count
                elif overflow == "separate":
                    overflow_count += count
                continue

            assigned = False
            for index, (low, high, _) in enumerate(normalized_bins):
                if low <= length <= high:
                    values[index] += count
                    assigned = True
                    break
            if assigned:
                continue
            if length < normalized_bins[0][0]:
                if overflow == "clip":
                    values[0] += count
                elif overflow == "separate":
                    underflow += count
            elif length > normalized_bins[-1][1]:
                if overflow == "clip":
                    values[-1] += count
                elif overflow == "separate":
                    overflow_count += count

        if overflow == "separate":
            if underflow:
                labels = [f"<{normalized_bins[0][0]}"] + labels
                values = [underflow] + values
            if overflow_count:
                labels = labels + [f"{normalized_bins[-1][1]}+"]
                values = values + [overflow_count]
        return labels, values

    filtered = Counter()
    underflow = 0
    overflow_count = 0

    for length, count in sorted(counts.items()):
        if lower_cutoff is not None and length < lower_cutoff:
            if overflow == "drop":
                continue
            if overflow == "separate":
                underflow += count
            else:
                filtered[lower_cutoff] += count
            continue
        if upper_cutoff is not None and length > upper_cutoff:
            if overflow == "drop":
                continue
            if overflow == "separate":
                overflow_count += count
            else:
                filtered[upper_cutoff] += count
            continue
        filtered[length] += count

    labels = [str(length) for length in sorted(filtered)]
    values = [filtered[length] for length in sorted(filtered)]
    if overflow == "separate" and underflow:
        labels = [f"<{lower_cutoff}"] + labels
        values = [underflow] + values
    if overflow == "separate" and overflow_count:
        labels = labels + [f"{upper_cutoff}+"]
        values = values + [overflow_count]
    return labels, values


def _auto_run_length_bins(max_length, start_length=2):
    max_length = int(max_length)
    start_length = max(int(start_length), 2)
    if max_length < start_length:
        return []

    bins = []
    exact_end = min(max_length, max(start_length, 30))
    for value in range(start_length, exact_end + 1):
        bins.append((value, value, str(value)))

    range_templates = (
        (31, 35),
        (36, 40),
        (41, 45),
        (46, 50),
        (51, 60),
        (61, 70),
        (71, 80),
        (81, 90),
        (91, 100),
        (101, 110),
        (111, 125),
        (126, 140),
        (141, 160),
        (161, 180),
        (181, 200),
        (201, 225),
        (226, 250),
        (251, 275),
        (276, 300),
        (301, 330),
        (331, 360),
        (361, 400),
        (401, 450),
        (451, 500),
        (501, 560),
        (561, 620),
        (621, 750),
        (751, 900),
        (901, 1000),
    )

    for low, high in range_templates:
        if high < start_length or low > max_length:
            continue
        actual_low = max(low, start_length)
        actual_high = min(high, max_length)
        bins.append((actual_low, actual_high, f"{actual_low}-<br>{actual_high}"))

    last_high = bins[-1][1] if bins else start_length - 1
    if last_high < max_length:
        bins.append((last_high + 1, max_length, f"{last_high + 1}-<br>{max_length}"))

    return bins


def _auto_block_distance_bins(max_distance, start_distance=0):
    max_distance = int(max_distance)
    start_distance = max(int(start_distance), 0)
    if max_distance < start_distance:
        return []

    bins = []
    exact_end = min(max_distance, max(start_distance, 10))
    for value in range(start_distance, exact_end + 1):
        bins.append((value, value, str(value)))

    range_templates = (
        (11, 15),
        (16, 20),
        (21, 30),
        (31, 40),
        (41, 50),
    )

    for low, high in range_templates:
        if high < start_distance or low > max_distance:
            continue
        actual_low = max(low, start_distance)
        actual_high = min(high, max_distance)
        bins.append((actual_low, actual_high, f"{actual_low}-{actual_high}"))

    last_high = bins[-1][1] if bins else start_distance - 1
    if last_high < max_distance:
        bins.append((last_high + 1, max_distance, f"{last_high + 1}+"))

    return bins


def _address_change_bucket(value):
    value = max(int(value), 0)
    if value == 0:
        return "0"
    if value == 1:
        return "1"
    if value == 2:
        return "2"
    if value <= 5:
        return "3-5"
    if value <= 10:
        return "6-10"
    if value <= 25:
        return "11-25"
    if value <= 50:
        return "26-50"
    if value <= 100:
        return "51-100"
    return "101+"


def _collect_address_change_counts(wallet_profiles):
    address_change_counts = Counter()
    bot_counts = {
        "Not Bot": Counter(),
        "Bot": Counter(),
    }

    for profile in wallet_profiles.values():
        if not profile.streak_stats:
            continue

        total_streaks = sum(
            stats.streaks_ended_with_win + stats.streaks_ended_with_loss
            for stats in profile.streak_stats.values()
        )
        if total_streaks <= 0:
            continue

        address_changes = sum(
            getattr(stats, "address_changes", 0)
            for stats in profile.streak_stats.values()
        )
        address_change_counts[address_changes] += 1
        bot_key = "Bot" if profile.is_bot else "Not Bot"
        bot_counts[bot_key][address_changes] += 1

    return address_change_counts, bot_counts


def _bin_address_change_counts(raw_counts):
    binned = Counter({label: 0 for label in ADDRESS_CHANGE_BINS})
    for raw_value, count in raw_counts.items():
        binned[_address_change_bucket(raw_value)] += count
    return binned


def _summarize_address_change_counts(raw_counts):
    total_wallets = sum(raw_counts.values())
    changed_wallets = sum(count for value, count in raw_counts.items() if int(value) > 0)
    total_changes = sum(int(value) * count for value, count in raw_counts.items())
    avg_changes = total_changes / total_wallets if total_wallets > 0 else 0.0
    return total_wallets, changed_wallets, avg_changes


def create_bot_or_human_histogram(wallet_profiles, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    bot_wallets = set()
    human_wallets = set()

    for wallet_id, profile in wallet_profiles.items():
        if profile.is_bot_in_bets or profile.is_bot_in_streaks:
            bot_wallets.add(wallet_id)
        else:
            human_wallets.add(wallet_id)

    total_wallets = len(bot_wallets) + len(human_wallets)
    bot_pct = len(bot_wallets) / total_wallets * 100 if total_wallets > 0 else 0
    human_pct = len(human_wallets) / total_wallets * 100 if total_wallets > 0 else 0

    labels = ["<b>Human</b>", "<b>Bot</b>"]
    values = [len(human_wallets), len(bot_wallets)]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=labels,
        y=values,
        marker_color=[HUMAN_COLOR, BOT_COLOR],
        text=[f"<b>{value}</b>" for value in values],
        textposition="outside",
        textfont=dict(size=style["text_font_size"], color="black"),
        hovertemplate="<b>%{x}</b><br>Count: %{y}<extra></extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Bot vs Human Wallets - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Wallet Type</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            showgrid=False,
        ),
        yaxis=dict(
            title="<b>Number of Wallets</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>Total Wallets:</b> {total_wallets}<br>"
            f"<b>Human:</b> {len(human_wallets)} ({human_pct:.1f}%)<br>"
            f"<b>Bot:</b> {len(bot_wallets)} ({bot_pct:.1f}%)"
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

    _write_plot(fig, output_dir, "bot_vs_human", style)


def create_bot_or_human_histogram_from_counts(human_wallets, bot_wallets, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    total_wallets = human_wallets + bot_wallets
    bot_pct = bot_wallets / total_wallets * 100 if total_wallets > 0 else 0
    human_pct = human_wallets / total_wallets * 100 if total_wallets > 0 else 0

    labels = ["<b>Human</b>", "<b>Bot</b>"]
    values = [human_wallets, bot_wallets]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=labels,
        y=values,
        marker_color=[HUMAN_COLOR, BOT_COLOR],
        text=[f"<b>{value}</b>" for value in values],
        textposition="outside",
        textfont=dict(size=style["text_font_size"], color="black"),
        hovertemplate="<b>%{x}</b><br>Count: %{y}<extra></extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Bot vs Human Wallets - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Wallet Type</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            showgrid=False,
        ),
        yaxis=dict(
            title="<b>Number of Wallets</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>Total Wallets:</b> {total_wallets}<br>"
            f"<b>Human:</b> {human_wallets} ({human_pct:.1f}%)<br>"
            f"<b>Bot:</b> {bot_wallets} ({bot_pct:.1f}%)"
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

    _write_plot(fig, output_dir, "bot_vs_human", style)


def plot_bot_detection_overview(wallet_profiles, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    streaks_only = 0
    bets_only = 0
    both = 0
    humans = 0

    for profile in wallet_profiles.values():
        in_streaks = profile.is_bot_in_streaks
        in_bets = profile.is_bot_in_bets

        if in_streaks and in_bets:
            both += 1
        elif in_streaks:
            streaks_only += 1
        elif in_bets:
            bets_only += 1
        else:
            humans += 1

    total_wallets = len(wallet_profiles)
    total_bots = streaks_only + bets_only + both

    categories = [
        "<b>Bots in Bets Only</b>",
        "<b>Bots in Streaks Only</b>",
        "<b>Both</b>",
        "<b>Humans</b>",
    ]
    values = [bets_only, streaks_only, both, humans]
    colors = [MISMATCH_COLOR, MATCH_COLOR, NODE_HIGHLIGHT_COLOR, HUMAN_COLOR]

    fig = go.Figure()
    for category, value, color in zip(categories, values, colors):
        fig.add_trace(go.Bar(
            x=[category],
            y=[value],
            name=category,
            marker_color=color,
            hovertemplate=f"{category}: %{{y}}<extra></extra>",
        ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Behavior Flag Overview - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Category</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=20, color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Wallets</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="group",
        legend=dict(
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>Total Wallets:</b> {total_wallets}<br>"
            f"<b>Total Bots:</b> {total_bots}<br>"
            f"<b>Bots in Bets Only:</b> {bets_only}<br>"
            f"<b>Bots in Streaks Only:</b> {streaks_only}<br>"
            f"<b>Both:</b> {both}<br>"
            f"<b>Humans:</b> {humans}"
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

    _write_plot(fig, output_dir, f"{strategy_name}_bot_detection_overview", style)


def plot_bot_detection_overview_from_counts(category_counts, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    bets_only = category_counts.get("bets_only", 0)
    streaks_only = category_counts.get("streaks_only", 0)
    both = category_counts.get("both", 0)
    humans = category_counts.get("humans", 0)
    total_wallets = bets_only + streaks_only + both + humans
    total_bots = bets_only + streaks_only + both

    categories = [
        "<b>Bots in Bets Only</b>",
        "<b>Bots in Streaks Only</b>",
        "<b>Both</b>",
        "<b>Humans</b>",
    ]
    values = [bets_only, streaks_only, both, humans]
    colors = [MISMATCH_COLOR, MATCH_COLOR, NODE_HIGHLIGHT_COLOR, HUMAN_COLOR]

    fig = go.Figure()
    for category, value, color in zip(categories, values, colors):
        fig.add_trace(go.Bar(
            x=[category],
            y=[value],
            name=category,
            marker_color=color,
            hovertemplate=f"{category}: %{{y}}<extra></extra>",
        ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Behavior Flag Overview - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Category</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=20, color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Wallets</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="group",
        legend=dict(
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>Total Wallets:</b> {total_wallets}<br>"
            f"<b>Total Bots:</b> {total_bots}<br>"
            f"<b>Bots in Bets Only:</b> {bets_only}<br>"
            f"<b>Bots in Streaks Only:</b> {streaks_only}<br>"
            f"<b>Both:</b> {both}<br>"
            f"<b>Humans:</b> {humans}"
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

    _write_plot(fig, output_dir, f"{strategy_name}_bot_detection_overview", style)


def plot_bot_human_heatmap(wallet_profiles, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    matrix = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]

    def get_x_index(status):
        if status is True:
            return 0
        if status is False:
            return 1
        return 2

    def get_y_index(status):
        if status is None:
            return 0
        if status is False:
            return 1
        return 2

    for profile in wallet_profiles.values():
        y_idx = get_y_index(profile.is_bot_in_bets)
        x_idx = get_x_index(profile.is_bot_in_streaks)
        matrix[y_idx][x_idx] += 1

    z_matrix = [[math.log10(value + 1) for value in row] for row in matrix]
    y_labels = [
        "<b>All Bets: Insufficient</b>",
        "<b>All Bets: Human</b>",
        "<b>All Bets: Bot</b>",
    ]
    x_labels = [
        "<b>Streak Bets: Bot</b>",
        "<b>Streak Bets: Human</b>",
        "<b>Streak Bets: Insufficient</b>",
    ]

    fig = go.Figure(data=go.Heatmap(
        z=z_matrix,
        x=x_labels,
        y=y_labels,
        colorscale=[[0.0, "#f2f2f2"], [0.5, MATCH_COLOR], [1.0, BOT_COLOR]],
        text=matrix,
        texttemplate="<b>%{text}</b>",
        textfont=dict(size=style["text_font_size"]),
        hovertemplate="Overall: %{y}<br>Strategy: %{x}<br>Count: %{text}<extra></extra>",
        showscale=False,
        xgap=2,
        ygap=2,
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>{display_name}: Behavior Classification Comparison</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Strategy-Bet Classification</b>",
            title_font=dict(size=20, color="black"),
            tickfont=dict(size=18, color="black"),
        ),
        yaxis=dict(
            title="<b>All-Bet Classification</b>",
            title_font=dict(size=20, color="black"),
            tickfont=dict(size=18, color="black"),
            autorange="reversed",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        width=max(style["width"], 1000),
        height=max(style["height"], 800),
        plot_bgcolor="white",
        paper_bgcolor="white",
    )

    fig.update_xaxes(showline=True, linewidth=1, linecolor="black", mirror=True)
    fig.update_yaxes(showline=True, linewidth=1, linecolor="black", mirror=True)

    _write_plot(fig, output_dir, f"{strategy_name}_bot_human_heatmap", style)


def plot_bot_human_heatmap_from_matrix(matrix, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    z_matrix = [[math.log10(value + 1) for value in row] for row in matrix]
    y_labels = [
        "<b>All Bets: Insufficient</b>",
        "<b>All Bets: Human</b>",
        "<b>All Bets: Bot</b>",
    ]
    x_labels = [
        "<b>Streak Bets: Bot</b>",
        "<b>Streak Bets: Human</b>",
        "<b>Streak Bets: Insufficient</b>",
    ]

    fig = go.Figure(data=go.Heatmap(
        z=z_matrix,
        x=x_labels,
        y=y_labels,
        colorscale=[[0.0, "#f2f2f2"], [0.5, MATCH_COLOR], [1.0, BOT_COLOR]],
        text=matrix,
        texttemplate="<b>%{text}</b>",
        textfont=dict(size=style["text_font_size"]),
        hovertemplate="Overall: %{y}<br>Strategy: %{x}<br>Count: %{text}<extra></extra>",
        showscale=False,
        xgap=2,
        ygap=2,
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>{display_name}: Behavior Classification Comparison</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Strategy-Bet Classification</b>",
            title_font=dict(size=20, color="black"),
            tickfont=dict(size=18, color="black"),
        ),
        yaxis=dict(
            title="<b>All-Bet Classification</b>",
            title_font=dict(size=20, color="black"),
            tickfont=dict(size=18, color="black"),
            autorange="reversed",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        width=max(style["width"], 1000),
        height=max(style["height"], 800),
        plot_bgcolor="white",
        paper_bgcolor="white",
    )

    fig.update_xaxes(showline=True, linewidth=1, linecolor="black", mirror=True)
    fig.update_yaxes(showline=True, linewidth=1, linecolor="black", mirror=True)

    _write_plot(fig, output_dir, f"{strategy_name}_bot_human_heatmap", style)


def plot_address_change_histogram(wallet_profiles, strategy_name, output_dir, style=None):
    raw_counts, _ = _collect_address_change_counts(wallet_profiles)
    plot_address_change_histogram_from_counts(raw_counts, strategy_name, output_dir, style=style)


def plot_address_change_histogram_from_counts(address_change_counts, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    if not address_change_counts:
        return

    binned_counts = _bin_address_change_counts(address_change_counts)
    total_wallets, changed_wallets, avg_changes = _summarize_address_change_counts(address_change_counts)

    labels = [f"<b>{label}</b>" for label in ADDRESS_CHANGE_BINS]
    values = [binned_counts[label] for label in ADDRESS_CHANGE_BINS]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=labels,
        y=values,
        marker_color=NODE_HIGHLIGHT_COLOR,
        text=[f"<b>{value:,}</b>" if value > 0 else "" for value in values],
        textposition="outside",
        textfont=dict(size=style["text_font_size"], color="black"),
        hovertemplate="Address changes: %{x}<br>Wallets: %{y}<extra></extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Address-Change Distribution - {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Address Changes per Wallet</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Wallets</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            type="log",
            dtick=1,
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
            f"<b>Wallets With Strategy Streaks:</b> {total_wallets:,}<br>"
            f"<b>Wallets With >=1 Address Change:</b> {changed_wallets:,}<br>"
            f"<b>Average Address Changes:</b> {avg_changes:.2f}"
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

    _write_plot(fig, output_dir, f"{strategy_name}_address_change_histogram", style)


def plot_address_change_bot_heatmap(wallet_profiles, strategy_name, output_dir, style=None):
    _, bot_counts = _collect_address_change_counts(wallet_profiles)
    plot_address_change_bot_heatmap_from_counts(bot_counts, strategy_name, output_dir, style=style)


def plot_address_change_bot_heatmap_from_counts(address_change_bot_counts, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    bot_raw_counts = address_change_bot_counts.get("Bot", {})
    not_bot_raw_counts = address_change_bot_counts.get("Not Bot", {})
    if not bot_raw_counts and not not_bot_raw_counts:
        return

    bot_binned = _bin_address_change_counts(bot_raw_counts)
    not_bot_binned = _bin_address_change_counts(not_bot_raw_counts)

    matrix = [
        [not_bot_binned[label] for label in ADDRESS_CHANGE_BINS],
        [bot_binned[label] for label in ADDRESS_CHANGE_BINS],
    ]
    z_matrix = [[math.log10(value + 1) for value in row] for row in matrix]

    total_wallets = sum(sum(row) for row in matrix)
    total_bots = sum(matrix[1])
    changed_wallets = sum(
        count
        for value, count in not_bot_raw_counts.items()
        if int(value) > 0
    ) + sum(
        count
        for value, count in bot_raw_counts.items()
        if int(value) > 0
    )

    fig = go.Figure(data=go.Heatmap(
        z=z_matrix,
        x=[f"<b>{label}</b>" for label in ADDRESS_CHANGE_BINS],
        y=["<b>Not Bot</b>", "<b>Bot</b>"],
        colorscale=[[0.0, "#f2f2f2"], [0.5, MATCH_COLOR], [1.0, BOT_COLOR]],
        text=matrix,
        texttemplate="<b>%{text}</b>",
        textfont=dict(size=style["text_font_size"]),
        hovertemplate="Wallet class: %{y}<br>Address changes: %{x}<br>Wallets: %{text}<extra></extra>",
        showscale=False,
        xgap=2,
        ygap=2,
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>{display_name}: Address Changes vs Bot Flag</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Address Changes per Wallet</b>",
            title_font=dict(size=20, color="black"),
            tickfont=dict(size=18, color="black"),
        ),
        yaxis=dict(
            title="<b>Wallet Bot Flag</b>",
            title_font=dict(size=20, color="black"),
            tickfont=dict(size=18, color="black"),
            autorange="reversed",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        width=max(style["width"], 1000),
        height=max(style["height"], 700),
        plot_bgcolor="white",
        paper_bgcolor="white",
    )

    fig.add_annotation(
        text=(
            f"<b>Wallets With Strategy Streaks:</b> {total_wallets:,}<br>"
            f"<b>Bots:</b> {total_bots:,}<br>"
            f"<b>Wallets With >=1 Address Change:</b> {changed_wallets:,}"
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

    fig.update_xaxes(showline=True, linewidth=1, linecolor="black", mirror=True)
    fig.update_yaxes(showline=True, linewidth=1, linecolor="black", mirror=True)

    _write_plot(fig, output_dir, f"{strategy_name}_address_change_bot_heatmap", style)


def plot_consecutive_block_pos_histogram(wallet_profiles, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    all_bets_label = f"<b>All Bets in {display_name} Wallets</b>"
    streak_bets_label = f"<b>{display_name} Streak Bets</b>"

    bets_distances = Counter()
    streak_distances = Counter()

    for profile in wallet_profiles.values():
        for stats in profile.visit_stats.values():
            bets_distances.update(stats.block_pos_distances)
        for stats in profile.streak_stats.values():
            streak_distances.update(stats.block_pos_distances)

    if not bets_distances and not streak_distances:
        return

    max_distance = 50
    all_distances = sorted(
        distance for distance in (set(bets_distances) | set(streak_distances))
        if distance <= max_distance
    )
    axis_settings = _numeric_axis_settings(all_distances)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(distance, 0) for distance in all_distances],
        name=all_bets_label,
        marker_color=HUMAN_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>All Bets in {display_name} Wallets</extra>",
    ))
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(distance, 0) for distance in all_distances],
        name=streak_bets_label,
        marker_color=BOT_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>{display_name} Streak Bets</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=(
                f"<b>Block Position Distance Distribution - {display_name}</b><br>"
                f"<b>All Bets vs. Detected {display_name} Streak Bets</b>"
            ),
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Block Position Distance</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=20, color="black"),
            **axis_settings,
        ),
        yaxis=dict(
            title="<b>Count</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            type="log",
            dtick=1,
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="overlay",
        legend=dict(
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>All Bet Pairs in {display_name} Wallets:</b> {sum(bets_distances.values()):,}<br>"
            f"<b>{display_name} Streak Pairs:</b> {sum(streak_distances.values()):,}"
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

    _write_plot(fig, output_dir, f"{strategy_name}_block_pos_distances", style)


def plot_consecutive_block_pos_histogram_from_counts(bets_distances, streak_distances, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    all_bets_label = f"<b>All Bets in {display_name} Wallets</b>"
    streak_bets_label = f"<b>{display_name} Streak Bets</b>"

    if not bets_distances and not streak_distances:
        return

    max_distance = 50
    all_distances = sorted(
        distance for distance in (set(bets_distances) | set(streak_distances))
        if distance <= max_distance
    )

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(distance, 0) for distance in all_distances],
        name=all_bets_label,
        marker_color=HUMAN_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>All Bets in {display_name} Wallets</extra>",
    ))
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(distance, 0) for distance in all_distances],
        name=streak_bets_label,
        marker_color=BOT_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>{display_name} Streak Bets</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=(
                f"<b>Block Position Distance Distribution - {display_name}</b><br>"
                f"<b>All Bets vs. Detected {display_name} Streak Bets</b>"
            ),
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Block Position Distance</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=20, color="black"),
            dtick=1,
        ),
        yaxis=dict(
            title="<b>Count</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            type="log",
            dtick=1,
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="overlay",
        legend=dict(
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>All Bet Pairs in {display_name} Wallets:</b> {sum(bets_distances.values()):,}<br>"
            f"<b>{display_name} Streak Pairs:</b> {sum(streak_distances.values()):,}"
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

    _write_plot(fig, output_dir, f"{strategy_name}_block_pos_distances", style)


def plot_block_height_distance_histogram(wallet_profiles, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    all_bets_label = f"<b>All Bets in {display_name} Wallets</b>"
    streak_bets_label = f"<b>{display_name} Streak Bets</b>"
    top_margin = max(style["margin_top"] - 20, 180)
    right_margin = max(style["margin_right"] - 10, 24)

    bets_distances = Counter()
    streak_distances = Counter()

    for profile in wallet_profiles.values():
        for stats in profile.visit_stats.values():
            bets_distances.update(stats.block_height_distances)
        for stats in profile.streak_stats.values():
            streak_distances.update(stats.block_height_distances)

    if not bets_distances and not streak_distances:
        return

    max_distance = 50
    all_distances = sorted(
        distance for distance in (set(bets_distances) | set(streak_distances))
        if distance <= max_distance
    )
    axis_settings = _numeric_axis_settings(all_distances)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(distance, 0) for distance in all_distances],
        name=all_bets_label,
        marker_color=HUMAN_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>All Bets in {display_name} Wallets</extra>",
    ))
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(distance, 0) for distance in all_distances],
        name=streak_bets_label,
        marker_color=BOT_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>{display_name} Streak Bets</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=(
                f"<b>Block Height Distance Distribution - {display_name}</b><br>"
                f"<b>All Bets vs. Detected {display_name} Streak Bets</b>"
            ),
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Block Height Distance</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=max(style["tick_font_size"] + 4, 24), color="black"),
            **axis_settings,
        ),
        yaxis=dict(
            title="<b>Count</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            type="log",
            dtick=1,
        ),
        margin=dict(t=top_margin, r=right_margin),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="overlay",
        legend=dict(
            x=0.98,
            y=0.98,
            xanchor="right",
            yanchor="top",
            bgcolor="rgba(255,255,255,0.88)",
            bordercolor="black",
            borderwidth=1,
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>All Bet Pairs in {display_name} Wallets:</b> {sum(bets_distances.values()):,}<br>"
            f"<b>{display_name} Streak Pairs:</b> {sum(streak_distances.values()):,}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.11,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, f"{strategy_name}_block_height_distances", style)


def plot_block_height_distance_histogram_from_counts(bets_distances, streak_distances, strategy_name, output_dir, style=None):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    all_bets_label = f"<b>All Bets in {display_name} Wallets</b>"
    streak_bets_label = f"<b>{display_name} Streak Bets</b>"
    top_margin = max(style["margin_top"] - 20, 180)
    right_margin = max(style["margin_right"] - 10, 24)

    if not bets_distances and not streak_distances:
        return

    max_distance = 50
    all_distances = sorted(
        distance for distance in (set(bets_distances) | set(streak_distances))
        if distance <= max_distance
    )
    axis_settings = _numeric_axis_settings(all_distances)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(distance, 0) for distance in all_distances],
        name=all_bets_label,
        marker_color=HUMAN_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>All Bets in {display_name} Wallets</extra>",
    ))
    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(distance, 0) for distance in all_distances],
        name=streak_bets_label,
        marker_color=BOT_COLOR,
        opacity=0.75,
        hovertemplate=f"Distance: %{{x}}<br>Count: %{{y}}<extra>{display_name} Streak Bets</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=(
                f"<b>Block Height Distance Distribution - {display_name}</b><br>"
                f"<b>All Bets vs. Detected {display_name} Streak Bets</b>"
            ),
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Block Height Distance</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=max(style["tick_font_size"] + 4, 24), color="black"),
            **axis_settings,
        ),
        yaxis=dict(
            title="<b>Count</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            type="log",
            dtick=1,
        ),
        margin=dict(t=top_margin, r=right_margin),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="overlay",
        legend=dict(
            x=0.98,
            y=0.98,
            xanchor="right",
            yanchor="top",
            bgcolor="rgba(255,255,255,0.88)",
            bordercolor="black",
            borderwidth=1,
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>All Bet Pairs in {display_name} Wallets:</b> {sum(bets_distances.values()):,}<br>"
            f"<b>{display_name} Streak Pairs:</b> {sum(streak_distances.values()):,}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.11,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, f"{strategy_name}_block_height_distances", style)


def plot_same_block_height_run_length_histogram(
    wallet_profiles,
    strategy_name,
    output_dir,
    style=None,
    lower_cutoff=None,
    upper_cutoff=None,
    custom_bins=None,
    overflow="drop",
):
    bets_run_lengths = Counter()
    streak_run_lengths = Counter()

    for profile in wallet_profiles.values():
        for stats in profile.visit_stats.values():
            bets_run_lengths.update(stats.same_block_height_run_lengths)
        for stats in profile.streak_stats.values():
            streak_run_lengths.update(stats.same_block_height_run_lengths)

    plot_same_block_height_run_length_histogram_from_counts(
        bets_run_lengths,
        streak_run_lengths,
        strategy_name,
        output_dir,
        style=style,
        lower_cutoff=lower_cutoff,
        upper_cutoff=upper_cutoff,
        custom_bins=custom_bins,
        overflow=overflow,
    )


def plot_same_block_height_run_length_histogram_from_counts(
    bets_run_lengths,
    streak_run_lengths,
    strategy_name,
    output_dir,
    style=None,
    lower_cutoff=None,
    upper_cutoff=None,
    custom_bins=None,
    overflow="drop",
):
    style = _style_with_overrides(style)
    plot_style = dict(style)
    display_name = get_strategy_display_name(strategy_name)
    all_bets_label = f"<b>All Bets in {display_name} Wallets</b>"
    streak_bets_label = f"<b>{display_name} Streak Bets</b>"
    run_all_color = "#009E73"
    run_streak_color = "#D55E00"
    top_margin = max(plot_style["margin_top"] + 20, 220)
    right_margin = max(plot_style["margin_right"] - 10, 24)

    if not bets_run_lengths and not streak_run_lengths:
        return

    filtered_bets = _filter_exact_counter_series(
        bets_run_lengths,
        lower_cutoff=lower_cutoff,
        upper_cutoff=upper_cutoff,
        min_value=2,
    )
    filtered_streaks = _filter_exact_counter_series(
        streak_run_lengths,
        lower_cutoff=lower_cutoff,
        upper_cutoff=upper_cutoff,
        min_value=2,
    )
    x_values = sorted(set(filtered_bets) | set(filtered_streaks))
    if not x_values:
        return

    if len(x_values) > 200:
        plot_style["width"] = max(plot_style["width"], 2400)
        plot_style["height"] = max(plot_style["height"], 860)
    elif len(x_values) > 120:
        plot_style["width"] = max(plot_style["width"], 2000)
        plot_style["height"] = max(plot_style["height"], 820)
    x_labels = [str(length) for length in x_values]
    tickvals = None
    if len(x_labels) > 40:
        target_ticks = 20
        step = max((len(x_labels) + target_ticks - 1) // target_ticks, 1)
        tickvals = x_labels[::step]
        if x_labels[-1] not in tickvals:
            tickvals.append(x_labels[-1])
    bet_summary = _run_length_summary(filtered_bets, min_value=2)
    streak_summary = _run_length_summary(filtered_streaks, min_value=2)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x_labels,
        y=[filtered_bets.get(length, 0) for length in x_values],
        name=all_bets_label,
        marker_color=run_all_color,
        opacity=0.74,
        hovertemplate=f"Run Length: %{{x}}<br>Count: %{{y}}<extra>All Bets in {display_name} Wallets</extra>",
    ))
    fig.add_trace(go.Bar(
        x=x_labels,
        y=[filtered_streaks.get(length, 0) for length in x_values],
        name=streak_bets_label,
        marker_color=run_streak_color,
        opacity=0.74,
        hovertemplate=f"Run Length: %{{x}}<br>Count: %{{y}}<extra>{display_name} Streak Bets</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=(
                f"<b>Same-Height Bets Run Length Distribution - {display_name}</b><br>"
                f"<b>All Bets vs. Detected {display_name} Streak Bets</b>"
            ),
            font=dict(size=plot_style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Run Length (Bets)</b>",
            title_font=dict(size=plot_style["axis_title_font_size"], color="black"),
            tickfont=dict(size=max(plot_style["tick_font_size"] + 4, 24), color="black"),
            type="category",
            categoryorder="array",
            categoryarray=x_labels,
            tickmode="array" if tickvals is not None else "auto",
            tickvals=tickvals,
            ticktext=tickvals,
            tickangle=0,
            automargin=True,
            ticklabeloverflow="allow",
        ),
        yaxis=dict(
            title="<b>Count</b>",
            title_font=dict(size=plot_style["axis_title_font_size"], color="black"),
            tickfont=dict(size=plot_style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            type="log",
            dtick=1,
            automargin=True,
        ),
        margin=dict(t=top_margin, r=max(right_margin, 90), b=185, l=110),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="overlay",
        legend=dict(
            x=0.98,
            y=0.98,
            xanchor="right",
            yanchor="top",
            bgcolor="rgba(255,255,255,0.84)",
            bordercolor="rgba(0,0,0,0)",
            borderwidth=0,
            font=dict(size=plot_style["legend_font_size"], color="black"),
            title_font=dict(size=plot_style["legend_title_font_size"], color="black"),
        ),
        height=plot_style["height"],
        width=plot_style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>All Bet Pairs in {display_name} Wallets:</b> {bet_summary['zero_distance_pairs']:,}<br>"
            f"<b>{display_name} Streak Pairs:</b> {streak_summary['zero_distance_pairs']:,}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.14,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=plot_style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, f"{strategy_name}_block_height_zero_run_lengths", plot_style)


def plot_block_height_distance_cumulative_thresholds(wallet_profiles, strategy_name, output_dir, style=None):
    bets_distances = Counter()
    streak_distances = Counter()

    for profile in wallet_profiles.values():
        for stats in profile.visit_stats.values():
            bets_distances.update(stats.block_height_distances)
        for stats in profile.streak_stats.values():
            streak_distances.update(stats.block_height_distances)

    plot_block_height_distance_cumulative_thresholds_from_counts(
        bets_distances,
        streak_distances,
        strategy_name,
        output_dir,
        style=style,
    )


def plot_block_height_distance_cumulative_thresholds_from_counts(
    bets_distances,
    streak_distances,
    strategy_name,
    output_dir,
    style=None,
):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    all_bets_label = f"<b>All Bets in {display_name} Wallets</b>"
    streak_bets_label = f"<b>{display_name} Streak Bets</b>"

    bet_thresholds, bet_values = _cumulative_leq_series(bets_distances, min_value=0)
    streak_thresholds, streak_values = _cumulative_leq_series(streak_distances, min_value=0)
    thresholds = sorted(set(bet_thresholds) | set(streak_thresholds))
    if not thresholds:
        return

    bet_lookup = dict(zip(bet_thresholds, bet_values))
    streak_lookup = dict(zip(streak_thresholds, streak_values))
    axis_settings = _numeric_axis_settings(thresholds)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=thresholds,
        y=[bet_lookup.get(threshold, 0) for threshold in thresholds],
        mode="lines+markers",
        name=all_bets_label,
        line=dict(color=HUMAN_COLOR, width=3),
        marker=dict(size=7, color=HUMAN_COLOR),
        hovertemplate=f"Threshold: %{{x}}<br>Pairs with distance <= threshold: %{{y}}<extra>All Bets in {display_name} Wallets</extra>",
    ))
    fig.add_trace(go.Scatter(
        x=thresholds,
        y=[streak_lookup.get(threshold, 0) for threshold in thresholds],
        mode="lines+markers",
        name=streak_bets_label,
        line=dict(color=BOT_COLOR, width=3),
        marker=dict(size=7, color=BOT_COLOR),
        hovertemplate=f"Threshold: %{{x}}<br>Pairs with distance <= threshold: %{{y}}<extra>{display_name} Streak Bets</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=(
                f"<b>Cumulative Block Height Distance Thresholds - {display_name}</b><br>"
                f"<b>All Bets vs. Detected {display_name} Streak Bets</b>"
            ),
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Block Height Distance Threshold</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=max(style["tick_font_size"] + 4, 24), color="black"),
            automargin=True,
            **axis_settings,
        ),
        yaxis=dict(
            title="<b>Cumulative Count (Distance <= Threshold)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            rangemode="tozero",
            automargin=True,
        ),
        margin=dict(t=max(style["margin_top"] - 20, 180), r=max(style["margin_right"] - 10, 24)),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(
            x=0.98,
            y=0.98,
            xanchor="right",
            yanchor="top",
            bgcolor="rgba(255,255,255,0.88)",
            bordercolor="black",
            borderwidth=1,
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>All Bet Pairs in {display_name} Wallets:</b> {sum(int(value) for value in bets_distances.values()):,}<br>"
            f"<b>{display_name} Streak Pairs:</b> {sum(int(value) for value in streak_distances.values()):,}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.11,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, f"{strategy_name}_block_height_distance_cumulative_thresholds", style)


def plot_same_block_height_run_length_cumulative_thresholds(wallet_profiles, strategy_name, output_dir, style=None):
    bets_run_lengths = Counter()
    streak_run_lengths = Counter()

    for profile in wallet_profiles.values():
        for stats in profile.visit_stats.values():
            bets_run_lengths.update(stats.same_block_height_run_lengths)
        for stats in profile.streak_stats.values():
            streak_run_lengths.update(stats.same_block_height_run_lengths)

    plot_same_block_height_run_length_cumulative_thresholds_from_counts(
        bets_run_lengths,
        streak_run_lengths,
        strategy_name,
        output_dir,
        style=style,
    )


def plot_same_block_height_run_length_cumulative_thresholds_from_counts(
    bets_run_lengths,
    streak_run_lengths,
    strategy_name,
    output_dir,
    style=None,
):
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)
    streak_bets_label = f"<b>{display_name} Streak Bets</b>"
    run_streak_color = "#D55E00"

    filtered_streaks = _filter_exact_counter_series(streak_run_lengths, min_value=2)
    run_lengths = sorted(filtered_streaks)
    if not run_lengths:
        return

    streak_thresholds, streak_values = _cumulative_geq_series(filtered_streaks, min_value=2)
    streak_lookup = dict(zip(streak_thresholds, streak_values))
    streak_summary = _run_length_summary(streak_run_lengths, min_value=2)
    axis_settings = _numeric_axis_settings(run_lengths)
    axis_settings["autorange"] = "reversed"

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=run_lengths,
        y=[streak_lookup.get(length, 0) for length in run_lengths],
        mode="lines",
        name=streak_bets_label,
        line=dict(color=run_streak_color, width=3),
        fill="tozeroy",
        fillcolor="rgba(213, 94, 0, 0.35)",
        hovertemplate=f"Run Length Threshold: %{{x}}<br>Cumulative streak run sequences (>= threshold): %{{y}}<extra>{display_name} Streak Bets</extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=(
                f"<b>Same-Height Run Length Thresholds (Cumulative) - {display_name} Streak Bets</b>"
            ),
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Run Length Threshold (Bets)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=max(style["tick_font_size"] + 4, 24), color="black"),
            automargin=True,
            **axis_settings,
        ),
        yaxis=dict(
            title="<b>Cumulative Streak Run Sequences (>= Threshold)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
            rangemode="tozero",
            automargin=True,
        ),
        margin=dict(t=max(style["margin_top"] + 20, 220), r=max(style["margin_right"] - 10, 24)),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(
            x=0.98,
            y=0.98,
            xanchor="right",
            yanchor="top",
            bgcolor="rgba(255,255,255,0.84)",
            bordercolor="rgba(0,0,0,0)",
            borderwidth=0,
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>{display_name} Streak Pairs:</b> {streak_summary['zero_distance_pairs']:,}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.14,
        xanchor="right",
        yanchor="bottom",
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, f"{strategy_name}_block_height_zero_run_length_cumulative_thresholds", style)
