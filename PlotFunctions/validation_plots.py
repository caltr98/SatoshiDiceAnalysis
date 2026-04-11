"""
validation_plots.py
-------------------
Visualization functions for algorithm validation:
- plot_mismatch_by_timestamp      — matches vs mismatches grouped by hour
- plot_days_back_to_fix_histogram — how many days back needed to fix mismatches
- plot_same_day_key_status_by_date
- plot_same_day_key_summary
- plot_same_day_fee_histogram
- plot_switch_window_comparison
"""

from __future__ import annotations

import os
from collections import Counter, defaultdict

import plotly.graph_objects as go

from .palette import MATCH_COLOR, MISMATCH_COLOR, MISSING_COLOR, get_strategy_display_name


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


def _style_with_overrides(style=None):
    merged = dict(PLOT_STYLE_DEFAULTS)
    if style:
        merged.update(style)
    return merged


def _normalise_base_name(file_name: str) -> str:
    return file_name[:-5] if file_name.endswith(".html") else file_name


def _write_plot(fig, output_dir, base_name, style):
    os.makedirs(output_dir, exist_ok=True)
    html_path = os.path.join(output_dir, f"{base_name}.html")
    pdf_path = os.path.join(output_dir, f"{base_name}.pdf")
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=max(style["width"], 1600), height=max(style["height"], 900))


def plot_mismatch_by_timestamp(timestamp_stats, output_dir, file_name, style=None):
    os.makedirs(output_dir, exist_ok=True)
    style = _style_with_overrides(style)

    hourly_stats = defaultdict(lambda: {"matches": 0, "mismatches": 0})
    for timestamp, stats in timestamp_stats.items():
        hour_key = timestamp[:13]
        hourly_stats[hour_key]["matches"] += stats["total"] - stats["mismatches"]
        hourly_stats[hour_key]["mismatches"] += stats["mismatches"]

    sorted_hours = sorted(hourly_stats.keys())
    matches = [hourly_stats[hour]["matches"] for hour in sorted_hours]
    mismatches = [hourly_stats[hour]["mismatches"] for hour in sorted_hours]

    total_matches = sum(matches)
    total_mismatches = sum(mismatches)
    total = total_matches + total_mismatches
    accuracy = total_matches / total * 100 if total > 0 else 0.0

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=sorted_hours,
        y=mismatches,
        name="<b>Mismatches</b>",
        marker_color=MISMATCH_COLOR,
        hovertemplate="<b>%{x}</b><br>Mismatches: %{y}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=sorted_hours,
        y=matches,
        name="<b>Matches</b>",
        marker_color=MATCH_COLOR,
        hovertemplate="<b>%{x}</b><br>Matches: %{y}<extra></extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Matches vs Mismatches by Hour — {file_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Time</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Bets</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="stack",
        legend=dict(
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>Total Validated:</b> {total}<br>"
            f"<b>Matches:</b> {total_matches}<br>"
            f"<b>Mismatches:</b> {total_mismatches}<br>"
            f"<b>Accuracy:</b> {accuracy:.2f}%"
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

    _write_plot(fig, output_dir, _normalise_base_name(file_name), style)


def plot_days_back_to_fix_histogram(days_back_counter, strategy_name, output_dir, style=None):
    os.makedirs(output_dir, exist_ok=True)
    style = _style_with_overrides(style)
    display_name = get_strategy_display_name(strategy_name)

    if not days_back_counter:
        print("No days back data to plot.")
        return

    sorted_days = sorted(days_back_counter.keys())
    counts = [days_back_counter[day] for day in sorted_days]
    labels = [f"<b>Day -{day}</b>" for day in sorted_days]

    total_fixed = sum(counts)
    max_days = max(sorted_days)

    fig = go.Figure(go.Bar(
        x=labels,
        y=counts,
        marker_color=MATCH_COLOR,
        hovertemplate="%{x}<br>Fixed: %{y} bets<extra></extra>",
        text=[f"<b>{count}</b>" for count in counts],
        textposition="outside",
        textfont=dict(size=style["text_font_size"], color="black"),
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Days Back Required to Fix Mismatch — {display_name}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Days Back</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Bets Fixed</b>",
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
            f"<b>Total Fixed:</b> {total_fixed}<br>"
            f"<b>Max Days Back:</b> {max_days}"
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

    _write_plot(fig, output_dir, "days_back_to_fix", style)


def plot_same_day_key_status_by_date(daily_stats, algorithm_label, output_dir, file_name, style=None):
    os.makedirs(output_dir, exist_ok=True)
    style = _style_with_overrides(style)

    dates = sorted(daily_stats.keys())
    if not dates:
        print(f"No same-day stats available for {algorithm_label}.")
        return

    matches = [daily_stats[date]["match"] for date in dates]
    mismatches = [daily_stats[date]["mismatch"] for date in dates]
    missing = [daily_stats[date]["missing"] for date in dates]
    total_computable = sum(matches) + sum(mismatches)
    total_missing = sum(missing)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=dates,
        y=mismatches,
        name="<b>Mismatch</b>",
        marker_color=MISMATCH_COLOR,
        hovertemplate="<b>%{x}</b><br>Mismatches: %{y}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=dates,
        y=matches,
        name="<b>Match</b>",
        marker_color=MATCH_COLOR,
        hovertemplate="<b>%{x}</b><br>Matches: %{y}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=dates,
        y=missing,
        name="<b>Not Computable</b>",
        marker_color=MISSING_COLOR,
        hovertemplate="<b>%{x}</b><br>Not Computable: %{y}<extra></extra>",
    ))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Same-Day Key Status by Date — {algorithm_label}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Bet Date</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Wagers</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="stack",
        legend=dict(
            title="<b>Status</b>",
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    fig.add_annotation(
        text=(
            f"<b>Computable:</b> {total_computable}<br>"
            f"<b>Not Computable:</b> {total_missing}"
        ),
        xref="paper",
        yref="paper",
        x=1.0,
        y=1.15,
        showarrow=False,
        align="right",
        font=dict(size=style["annotation_font_size"], color="black"),
        bgcolor="white",
        bordercolor="black",
        borderwidth=2,
    )

    _write_plot(fig, output_dir, _normalise_base_name(file_name), style)


def plot_same_day_key_summary(summary_rows, output_dir, file_name="same_day_key_summary.html", style=None):
    os.makedirs(output_dir, exist_ok=True)
    style = _style_with_overrides(style)

    if not summary_rows:
        print("No same-day key summary data to plot.")
        return

    algorithms = [row["algorithm"] for row in summary_rows]
    computable = [row["computable"] for row in summary_rows]
    matches = [row["match"] for row in summary_rows]
    mismatches = [row["mismatch"] for row in summary_rows]
    missing = [row["missing"] for row in summary_rows]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=algorithms, y=matches, name="<b>Match</b>", marker_color=MATCH_COLOR))
    fig.add_trace(go.Bar(x=algorithms, y=mismatches, name="<b>Mismatch</b>", marker_color=MISMATCH_COLOR))
    fig.add_trace(go.Bar(x=algorithms, y=missing, name="<b>Not Computable</b>", marker_color=MISSING_COLOR))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text="<b>Same-Day Key Validation Summary</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Algorithm</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Wagers</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="stack",
        legend=dict(
            title="<b>Status</b>",
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    for index, value in enumerate(computable):
        fig.add_annotation(
            x=algorithms[index],
            y=matches[index] + mismatches[index] + missing[index],
            text=f"<b>Computable:</b> {value}",
            showarrow=False,
            yshift=18,
            font=dict(size=style["annotation_font_size"], color="black"),
        )

    _write_plot(fig, output_dir, _normalise_base_name(file_name), style)


def plot_same_day_fee_histogram(status_fee_counts, algorithm_label, output_dir, file_name, style=None):
    os.makedirs(output_dir, exist_ok=True)
    style = _style_with_overrides(style)

    if not status_fee_counts:
        print(f"No fee validation data available for {algorithm_label}.")
        return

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
    labels = [bucket[2] for bucket in buckets]
    bold_labels = [f"<b>{label}</b>" for label in labels]

    bucketed = {
        "match": Counter(),
        "mismatch": Counter(),
        "missing": Counter(),
    }
    for status in bucketed:
        for fee, count in status_fee_counts.get(status, {}).items():
            bucketed[status][get_bucket_label(float(fee), buckets)] += count

    traces = [
        ("match", "<b>Same-Day Match</b>", MATCH_COLOR),
        ("mismatch", "<b>Same-Day Mismatch</b>", MISMATCH_COLOR),
    ]
    if any(bucketed["missing"].values()):
        traces.append(("missing", "<b>Not Computable</b>", MISSING_COLOR))

    fig = go.Figure()
    for status, name, color in traces:
        counts = [bucketed[status].get(label, 0) for label in labels]
        fig.add_trace(go.Bar(
            x=bold_labels,
            y=counts,
            name=name,
            marker_color=color,
            hovertemplate="Fee: %{x}<br>Count: %{y}<extra>" + name.replace("<b>", "").replace("</b>", "") + "</extra>",
        ))

    total_match = sum(status_fee_counts.get("match", {}).values())
    total_mismatch = sum(status_fee_counts.get("mismatch", {}).values())
    total_missing = sum(status_fee_counts.get("missing", {}).values())
    total = total_match + total_mismatch + total_missing

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text=f"<b>Fee Distribution by Same-Day Key Status — {algorithm_label}</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Fee Amount (BTC)</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
        ),
        yaxis=dict(
            title="<b>Number of Wagers</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            type="log",
            gridcolor="lightgrey",
            dtick=1,
        ),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="group",
        legend=dict(
            title="<b>Status</b>",
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
        margin=dict(t=style["margin_top"], r=style["margin_right"]),
    )

    annotation_lines = [
        f"<b>Total:</b> {total}",
        f"<b>Same-Day Match:</b> {total_match}",
        f"<b>Same-Day Mismatch:</b> {total_mismatch}",
    ]
    if total_missing:
        annotation_lines.append(f"<b>Not Computable:</b> {total_missing}")

    fig.add_annotation(
        text="<br>".join(annotation_lines),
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

    _write_plot(fig, output_dir, _normalise_base_name(file_name), style)


def plot_switch_window_comparison(daily_algorithm_rows, output_dir, file_name="switch_window_comparison.html", style=None):
    os.makedirs(output_dir, exist_ok=True)
    style = _style_with_overrides(style)

    if not daily_algorithm_rows:
        print("No switch-window comparison data to plot.")
        return

    x_labels = [f"{row['date']} {row['algorithm']}" for row in daily_algorithm_rows]
    matches = [row["match"] for row in daily_algorithm_rows]
    mismatches = [row["mismatch"] for row in daily_algorithm_rows]
    missing = [row["missing"] for row in daily_algorithm_rows]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=x_labels, y=matches, name="<b>Match</b>", marker_color=MATCH_COLOR))
    fig.add_trace(go.Bar(x=x_labels, y=mismatches, name="<b>Mismatch</b>", marker_color=MISMATCH_COLOR))
    fig.add_trace(go.Bar(x=x_labels, y=missing, name="<b>Not Computable</b>", marker_color=MISSING_COLOR))

    fig.update_layout(
        font=dict(size=18, color="black"),
        title=dict(
            text="<b>Disputed Switch Window Comparison</b>",
            font=dict(size=style["title_font_size"], color="black"),
        ),
        xaxis=dict(
            title="<b>Date / Algorithm</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            tickangle=30,
        ),
        yaxis=dict(
            title="<b>Number of Wagers</b>",
            title_font=dict(size=style["axis_title_font_size"], color="black"),
            tickfont=dict(size=style["tick_font_size"], color="black"),
            gridcolor="lightgrey",
        ),
        plot_bgcolor="white",
        paper_bgcolor="white",
        barmode="stack",
        legend=dict(
            title="<b>Status</b>",
            font=dict(size=style["legend_font_size"], color="black"),
            title_font=dict(size=style["legend_title_font_size"], color="black"),
        ),
        height=style["height"],
        width=style["width"],
    )

    _write_plot(fig, output_dir, _normalise_base_name(file_name), style)
