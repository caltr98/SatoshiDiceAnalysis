"""
bet_plots.py
------------
Visualization functions for bet amount analysis:
- plot_base_bet_amount_histogram    — distribution of base bet amounts
- plot_fee_match_mismatch_histogram — fee distribution for matched vs mismatched bets
- plot_binomial_bet_graph           — binomial distribution simulation per wallet
"""

import os
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from collections import Counter, defaultdict

def plot_base_bet_amount_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Stacked bar chart of base bet amount distribution across all wallets,
    broken down by dice address.

    Amounts are bucketed into BTC ranges so the X axis stays readable.
    Log-scale Y axis because bet counts can span several orders of magnitude.
    The annotation box in the top right shows the most frequent base bet and
    total streak count per address.
    """
    os.makedirs(output_dir, exist_ok=True)

    buckets = defaultdict(Counter)

    for wallet_id, profile in wallet_profiles.items():
        for address, stats in profile.streak_stats.items():
            if stats.base_bet_amounts:
                buckets[address].update(stats.base_bet_amounts)

    address_stats = {}
    for address, counter in buckets.items():
        total = sum(counter.values())
        most_common_amount, most_common_count = counter.most_common(1)[0]
        address_stats[address] = {
            'total_streaks': total,
            'most_common_bet': most_common_amount,
            'most_common_count': most_common_count
        }

    bet_buckets = [
        (0.0, 0.001, '0-0.001'),
        (0.001, 0.005, '0.001-0.005'),
        (0.005, 0.01, '0.005-0.01'),
        (0.01, 0.05, '0.01-0.05'),
        (0.05, 0.1, '0.05-0.1'),
        (0.1, 0.25, '0.1-0.25'),
        (0.25, 0.5, '0.25-0.5'),
        (0.5, 1.0, '0.5-1.0'),
        (1.0, float('inf'), '>1.0'),
    ]

    def get_bucket_label(amount):
        for low, high, label in bet_buckets:
            if low <= amount < high:
                return label
        return '>1.0'

    labels = [b[2] for b in bet_buckets]
    bold_labels = [f'<b>{label}</b>' for label in labels]
    colors = ['steelblue', 'orangered', 'green', 'purple', 'gold']

    fig = go.Figure()

    for i, (address, counter) in enumerate(sorted(buckets.items())):

        short_address = f"{address[:8]}..."

        binned = defaultdict(int)
        for amount, count in counter.items():
            binned[get_bucket_label(amount)] += count

        counts = [binned.get(label, 0) for label in labels]

        fig.add_trace(go.Bar(
            x=bold_labels,
            y=counts,
            name=f'<b>{short_address}</b>',
            marker_color=colors[i % len(colors)],
            opacity=1.0,
            hovertemplate='Base Bet: %{x} BTC<br>Count: %{y}<extra>' + short_address + '</extra>'
        ))

    annotation_lines = []
    for address, stats in sorted(address_stats.items()):
        short_address = f"{address[:8]}..."
        annotation_lines.append(
            f"<b>{short_address}</b> — "
            f"<b>Streaks:</b> {stats['total_streaks']} | "
            f"<b>Most Common:</b> {stats['most_common_bet']:.4f} BTC ({stats['most_common_count']}x)"
        )

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Base Bet Amount Distribution — {strategy_name}</b>',
            font=dict(size=24, color='black')
        ),
        xaxis=dict(
            title='<b>Base Bet Amount (BTC)</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=20, color='black'),  # 20px so the bucket labels don't overlap
        ),
        yaxis=dict(
            title='<b>Count (log scale)</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            type='log',
            gridcolor='lightgrey',
            dtick=1
        ),
        margin=dict(t=500, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='stack',
        legend=dict(
            title='<b>Address</b>',
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
    )

    fig.add_annotation(
        text='<br>'.join(annotation_lines),
        xref='paper', yref='paper',
        x=1.0, y=1.15,
        xanchor='right',
        yanchor='bottom',
        showarrow=False,
        align='right',
        font=dict(size=25, color='black'),
        bgcolor='white',
        bordercolor='black',
        borderwidth=2
    )

    html_path = os.path.join(output_dir, 'base_bet_histogram.html')
    pdf_path = os.path.join(output_dir, 'base_bet_histogram.pdf')
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Base bet histogram saved as HTML and PDF to '{output_dir}'.")

def plot_binomial_bet_graph(wallet_id, strategy_name, dice_address, results, path):
    """
    Simulates the expected win distribution under the null hypothesis (fair dice)
    and overlays the wallet's actual win count as a red dashed vertical line.

    Runs 1000 binomial trials with n = total bets and p = house win probability.
    A line far in the tail of the simulated distribution flags a statistically
    unusual win rate for this wallet.
    """
    n = results.total_win_loss
    simulated = np.random.default_rng().binomial(n, p=results.chance, size=1000)

    fig = go.Figure(data=[go.Histogram(
        x=simulated,
        marker_color='steelblue',
        opacity=0.8,
        hovertemplate='<b>Wins: %{x}</b><br>Frequency: %{y}<extra></extra>'
    )])

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Simulated Binomial Distribution on {dice_address}<br>(n={n}, p={results.chance})</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Number of Wins</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
        ),
        yaxis=dict(
            title='<b>Frequency</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey'
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        height=600
    )

    fig.add_vline(
        x=results.total_wins,
        line_color='red',
        line_dash='dash',
        line_width=3,
        annotation_text=(
            f'<b>Wins for Wallet : {wallet_id} using {strategy_name}</b><br>'
            f'<b>Wins : {results.total_wins} out of {n} Bets</b>'
        ),
        annotation_font=dict(size=20, color='red'),
        annotation_position='top right'
    )

    html_path = path
    pdf_path = path.replace('.html', '.pdf')

    os.makedirs(os.path.dirname(html_path), exist_ok=True)

    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Binomial distribution graph saved as HTML and PDF to '{os.path.dirname(html_path)}'.")