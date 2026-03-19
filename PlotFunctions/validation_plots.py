"""
validation_plots.py
-------------------
Visualization functions for algorithm validation:
- plot_mismatch_by_timestamp        — matches vs mismatches grouped by hour
- plot_days_back_to_fix_histogram — how many days back needed to fix mismatches
"""

import os
import plotly.graph_objects as go
from collections import Counter, defaultdict

def plot_mismatch_by_timestamp(timestamp_stats, output_dir, file_name):
    """
    Produces a stacked bar chart of secret-key matches vs mismatches grouped
    by hour, using the first 13 characters of each ISO timestamp as the key.

    Plotting by hour exposes time-based failure patterns in the secret-key
    resolution algorithm. A spike of mismatches clustered around midnight is
    the classic signature of a key-rotation boundary: bets placed just before
    midnight are verified against the new day's key, causing the algorithm to
    need to look back to the prior key. Persistent mismatches at other hours
    may indicate longer mempool delays or irregular key rotation schedules.

    Mismatches are rendered first (bottom of the stack) so their magnitude is
    directly readable from the Y axis without needing to subtract the matches
    layer. The annotation shows overall accuracy as a percentage.

    Expected shape of timestamp_stats:
        {
            '2013-04-02T14': {'total': 120, 'mismatches': 3},
            ...
        }
    """
    os.makedirs(output_dir, exist_ok=True)

    # Group raw per-timestamp stats into hourly buckets by truncating to 13 chars
    # (ISO format: 'YYYY-MM-DDTHH'), so all minutes within the same hour merge
    hourly_stats = defaultdict(lambda: {'matches': 0, 'mismatches': 0})
    for ts, stats in timestamp_stats.items():
        hour_key = ts[:13]
        hourly_stats[hour_key]['matches']    += stats['total'] - stats['mismatches']
        hourly_stats[hour_key]['mismatches'] += stats['mismatches']

    sorted_hours = sorted(hourly_stats.keys())
    matches    = [hourly_stats[h]['matches']    for h in sorted_hours]
    mismatches = [hourly_stats[h]['mismatches'] for h in sorted_hours]

    total_matches    = sum(matches)
    total_mismatches = sum(mismatches)
    total            = total_matches + total_mismatches
    # Guard against an empty stats dict to avoid ZeroDivisionError
    accuracy = total_matches / total * 100 if total > 0 else 0.0

    fig = go.Figure()

    # Mismatches drawn first so they form the bottom layer of the stack,
    # making their absolute count directly readable from the Y axis
    fig.add_trace(go.Bar(
        x=sorted_hours,
        y=mismatches,
        name='Mismatches',
        marker_color='orangered',
        hovertemplate='<b>%{x}</b><br>Mismatches: %{y}<extra></extra>'
    ))

    fig.add_trace(go.Bar(
        x=sorted_hours,
        y=matches,
        name='Matches',
        marker_color='steelblue',
        hovertemplate='<b>%{x}</b><br>Matches: %{y}<extra></extra>'
    ))

    fig.update_layout(
        title=dict(
            text=f'Matches vs Mismatches by Hour — {file_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Time',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Number of Bets',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey'
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='stack',
        legend=dict(font=dict(color='black')),
        height=500
    )

    # Overall validation summary in the top-right corner
    fig.add_annotation(
        text=(
            f"Total Validated: {total}<br>"
            f"Matches: {total_matches}<br>"
            f"Mismatches: {total_mismatches}<br>"
            f"Accuracy: {accuracy:.2f}%"
        ),
        xref='paper', yref='paper',
        x=1.0, y=1.15,
        showarrow=False,
        align='right',
        font=dict(size=12, color='black'),
        bgcolor='white',
        bordercolor='lightgrey',
        borderwidth=1
    )

    path = os.path.join(output_dir, f'{file_name}')
    fig.write_html(path)
    print(f"Graph saved to '{path}'.")

def plot_days_back_to_fix_histogram(days_back_counter, strategy_name, output_dir):
    """
    Plots how many days back the secret-key resolution algorithm had to search
    in order to fix each mismatch, one bar per day-offset value.

    The distribution shape diagnoses the cause of mismatches:
    - A dominant spike at Day -1 strongly suggests midnight key-rotation
      boundary issues: the bet was placed just before midnight but the
      algorithm initially tried the new day's key.
    - A long tail across multiple days points to mempool delays (the TX
      sat unconfirmed long enough to straddle several key rotations) or
      irregular server-side key rotation schedules.

    Count labels are displayed above each bar for quick reading. A log-scale
    Y axis keeps small day-offset values visible alongside the dominant spike.
    """
    os.makedirs(output_dir, exist_ok=True)

    if not days_back_counter:
        print("No days back data to plot.")
        return

    sorted_days  = sorted(days_back_counter.keys())
    counts       = [days_back_counter[d] for d in sorted_days]
    # Prefix with 'Day -' so labels clearly express lookback direction
    labels       = [f'Day -{d}' for d in sorted_days]

    total_fixed  = sum(counts)
    max_days     = max(sorted_days)

    fig = go.Figure(go.Bar(
        x=labels,
        y=counts,
        marker_color='steelblue',
        hovertemplate='%{x}<br>Fixed: %{y} bets<extra></extra>',
        text=counts,
        textposition='outside',      # count labels float above each bar
        textfont=dict(color='black')
    ))

    fig.update_layout(
        title=dict(
            text=f'Days Back Required to Fix Mismatch — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Days Back',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Number of Bets Fixed',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            type='log',
            gridcolor='lightgrey',
            dtick=1      # one gridline per order of magnitude
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        showlegend=False,
        height=500
    )

    # Summary annotation with total fixed count and furthest lookback needed
    fig.add_annotation(
        text=(
            f"Total Fixed: {total_fixed}<br>"
            f"Max Days Back: {max_days}"
        ),
        xref='paper', yref='paper',
        x=1.0, y=1.15,
        showarrow=False,
        align='right',
        font=dict(size=12, color='black'),
        bgcolor='white',
        bordercolor='lightgrey',
        borderwidth=1
    )

    path = os.path.join(output_dir, 'days_back_to_fix.html')
    fig.write_html(path)
    print(f"Days back to fix graph saved to '{path}'.")
