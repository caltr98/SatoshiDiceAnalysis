"""
validation_plots.py
-------------------
Visualization functions for algorithm validation:
- plot_mismatch_by_timestamp        — matches vs mismatches grouped by hour
- plot_days_back_to_fix_histogram   — how many days back needed to fix mismatches
- plot_fee_match_mismatch_histogram — fee distribution for matched vs mismatched bets
"""

import os
import plotly.graph_objects as go
from collections import Counter, defaultdict

def plot_mismatch_by_timestamp(timestamp_stats, output_dir, file_name):
    """
    Stacked bar chart of secret-key matches vs mismatches grouped by hour.

    A spike of mismatches around midnight is the classic key-rotation boundary
    signature — bets placed just before midnight get checked against the new
    day's key. Mismatches are rendered at the bottom of the stack so their
    magnitude is directly readable from the Y axis.

    Expected shape of timestamp_stats:
        {
            '2013-04-02T14': {'total': 120, 'mismatches': 3},
            ...
        }
    """
    os.makedirs(output_dir, exist_ok=True)

    hourly_stats = defaultdict(lambda: {'matches': 0, 'mismatches': 0})
    for ts, stats in timestamp_stats.items():
        hour_key = ts[:13]
        hourly_stats[hour_key]['matches'] += stats['total'] - stats['mismatches']
        hourly_stats[hour_key]['mismatches'] += stats['mismatches']

    sorted_hours = sorted(hourly_stats.keys())
    matches = [hourly_stats[h]['matches'] for h in sorted_hours]
    mismatches = [hourly_stats[h]['mismatches'] for h in sorted_hours]

    total_matches = sum(matches)
    total_mismatches = sum(mismatches)
    total = total_matches + total_mismatches
    accuracy = total_matches / total * 100 if total > 0 else 0.0

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=sorted_hours,
        y=mismatches,
        name='<b>Mismatches</b>',
        marker_color='red',
        hovertemplate='<b>%{x}</b><br>Mismatches: %{y}<extra></extra>'
    ))

    fig.add_trace(go.Bar(
        x=sorted_hours,
        y=matches,
        name='<b>Matches</b>',
        marker_color='green',
        hovertemplate='<b>%{x}</b><br>Matches: %{y}<extra></extra>'
    ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Matches vs Mismatches by Hour — {file_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Time</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
        ),
        yaxis=dict(
            title='<b>Number of Bets</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey'
        ),
        margin=dict(t=300, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='stack',
        legend=dict(
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
    )

    fig.add_annotation(
        text=(
            f"<b>Total Validated:</b> {total}<br>"
            f"<b>Matches:</b> {total_matches}<br>"
            f"<b>Mismatches:</b> {total_mismatches}<br>"
            f"<b>Accuracy:</b> {accuracy:.2f}%"
        ),
        xref='paper', yref='paper',
        x=1.0, y=1.15,
        xanchor='right',
        yanchor='bottom',
        showarrow=False,
        align='right',
        font=dict(size=24, color='black'),
        bgcolor='white',
        bordercolor='black',
        borderwidth=2
    )

    base_name = file_name.replace('.html', '')

    html_path = os.path.join(output_dir, f'{base_name}.html')
    pdf_path = os.path.join(output_dir, f'{base_name}.pdf')

    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Graph saved as HTML and PDF to '{output_dir}'.")

def plot_days_back_to_fix_histogram(days_back_counter, strategy_name, output_dir):
    """
    Bar chart of how many days back the key-resolution algorithm had to search
    to fix each mismatch.

    A dominant spike at Day -1 means most mismatches were key-rotation boundary
    issues (bet placed just before midnight). A long tail across multiple days
    points to mempool delays or irregular key rotation. Log Y axis keeps small
    day-offset values visible alongside the dominant spike.
    """
    os.makedirs(output_dir, exist_ok=True)

    if not days_back_counter:
        print("No days back data to plot.")
        return

    sorted_days = sorted(days_back_counter.keys())
    counts = [days_back_counter[d] for d in sorted_days]
    labels = [f'<b>Day -{d}</b>' for d in sorted_days]

    total_fixed = sum(counts)
    max_days = max(sorted_days)

    fig = go.Figure(go.Bar(
        x=labels,
        y=counts,
        marker_color='steelblue',
        hovertemplate='%{x}<br>Fixed: %{y} bets<extra></extra>',
        text=[f'<b>{c}</b>' for c in counts],
        textposition='outside',
        textfont=dict(size=24, color='black')
    ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Days Back Required to Fix Mismatch — {strategy_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Days Back</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black')
        ),
        yaxis=dict(
            title='<b>Number of Bets Fixed</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            type='log',
            gridcolor='lightgrey',
            dtick=1
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        showlegend=False,
        height=600
    )

    fig.add_annotation(
        text=(
            f"<b>Total Fixed:</b> {total_fixed}<br>"
            f"<b>Max Days Back:</b> {max_days}"
        ),
        xref='paper', yref='paper',
        x=1.0, y=1.15,
        xanchor='right',
        yanchor='bottom',
        showarrow=False,
        align='right',
        font=dict(size=24, color='black'),
        bgcolor='white',
        bordercolor='black',
        borderwidth=2
    )

    html_path = os.path.join(output_dir, 'days_back_to_fix.html')
    pdf_path = os.path.join(output_dir, 'days_back_to_fix.pdf')

    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Days back to fix graph saved as HTML and PDF to '{output_dir}'.")

def plot_fee_match_mismatch_histogram(match_fees, mismatch_fees, strategy_name, output_dir):
    """
    Overlaid bar chart comparing transaction fee distributions for matched vs
    mismatched bets.

    Matched = secret key found on the expected date. Mismatched = algorithm had
    to look back to a prior key rotation. Overlaying both shows whether faster-
    confirming (higher-fee) transactions are more or less likely to hit a
    key-rotation boundary. Log Y axis handles the skewed fee distribution.
    """

    def get_bucket_label(fee, buckets):
        for low, high, label in buckets:
            if low <= fee < high:
                return label
        return '>0.005'

    os.makedirs(output_dir, exist_ok=True)

    buckets = [
        (0.0, 0.0005, '0-0.0005'),
        (0.0005, 0.001, '0.0005-0.001'),
        (0.001, 0.0015, '0.001-0.0015'),
        (0.0015, 0.002, '0.0015-0.002'),
        (0.002, 0.003, '0.002-0.003'),
        (0.003, 0.004, '0.003-0.004'),
        (0.004, 0.005, '0.004-0.005'),
        (0.005, float('inf'), '>0.005'),
    ]

    match_buckets = defaultdict(int)
    mismatch_buckets = defaultdict(int)

    for fee, count in match_fees.items():
        match_buckets[get_bucket_label(fee, buckets)] += count

    for fee, count in mismatch_fees.items():
        mismatch_buckets[get_bucket_label(fee, buckets)] += count

    labels = [b[2] for b in buckets]
    bold_labels = [f'<b>{label}</b>' for label in labels]
    match_counts = [match_buckets.get(label, 0) for label in labels]
    mismatch_counts = [mismatch_buckets.get(label, 0) for label in labels]

    total_matches = sum(match_fees.values())
    total_mismatches = sum(mismatch_fees.values())
    total = total_matches + total_mismatches

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=bold_labels,
        y=match_counts,
        name='<b>Match</b>',
        marker_color='steelblue',
        opacity=1.0,
        hovertemplate='Fee: %{x} BTC<br>Count: %{y}<extra>Match</extra>'
    ))

    fig.add_trace(go.Bar(
        x=bold_labels,
        y=mismatch_counts,
        name='<b>Mismatch</b>',
        marker_color='orangered',
        opacity=1.0,
        hovertemplate='Fee: %{x} BTC<br>Count: %{y}<extra>Mismatch</extra>'
    ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Fee Distribution — {strategy_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Fee Amount (BTC)</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black')
        ),
        yaxis=dict(
            title='<b>Count (log scale)</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            type='log',
            gridcolor='lightgrey',
            dtick=1
        ),
        margin=dict(t=300, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='overlay',
        legend=dict(
            title='<b>Type</b>',
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
    )

    fig.add_annotation(
        text=(
            f"<b>Total Bets:</b> {total}<br>"
            f"<b>Matched:</b> {total_matches}<br>"
            f"<b>Mismatched:</b> {total_mismatches}"
        ),
        xref='paper', yref='paper',
        x=1.0, y=1.15,
        xanchor='right',
        yanchor='bottom',
        showarrow=False,
        align='right',
        font=dict(size=24, color='black'),
        bgcolor='white',
        bordercolor='black',
        borderwidth=2
    )

    html_path = os.path.join(output_dir, 'fee_histogram.html')
    pdf_path = os.path.join(output_dir, 'fee_histogram.pdf')

    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Fee histogram saved as HTML and PDF to '{output_dir}'.")