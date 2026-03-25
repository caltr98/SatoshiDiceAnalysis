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
    Plots the distribution of base bet amounts across all wallets and addresses.
    Helps identify the most common starting wagers used within the strategy.

    Amounts are bucketed into BTC ranges for readability, and bars are stacked
    per dice address. A log-scale Y axis is used because bet counts can span
    several orders of magnitude. A summary annotation shows the most frequent
    base bet and total streak count for each address.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Aggregate base bet amounts per dice address across all wallet profiles
    buckets = defaultdict(Counter)

    for wallet_id, profile in wallet_profiles.items():
        for address, stats in profile.streak_stats.items():
            if stats.base_bet_amounts:
                buckets[address].update(stats.base_bet_amounts)

    # Compute per-address summary stats for the annotation panel
    address_stats = {}
    for address, counter in buckets.items():
        total = sum(counter.values())
        most_common_amount, most_common_count = counter.most_common(1)[0]
        address_stats[address] = {
            'total_streaks':    total,
            'most_common_bet':  most_common_amount,
            'most_common_count': most_common_count
        }

    # BTC amount ranges used to bin individual bet values
    bet_buckets = [
        (0.0,   0.001,        '0-0.001'),
        (0.001, 0.005,        '0.001-0.005'),
        (0.005, 0.01,         '0.005-0.01'),
        (0.01,  0.05,         '0.01-0.05'),
        (0.05,  0.1,          '0.05-0.1'),
        (0.1,   0.25,         '0.1-0.25'),
        (0.25,  0.5,          '0.25-0.5'),
        (0.5,   1.0,          '0.5-1.0'),
        (1.0,   float('inf'), '>1.0'),
    ]

    def get_bucket_label(amount):
        """Returns the display label for the BTC range that contains amount."""
        for low, high, label in bet_buckets:
            if low <= amount < high:
                return label
        return '>1.0'

    labels = [b[2] for b in bet_buckets]
    # Cycle through this palette when there are more addresses than colors
    colors = ['steelblue', 'orangered', 'green', 'purple', 'gold']

    fig = go.Figure()

    for i, (address, counter) in enumerate(sorted(buckets.items())):

        # Bin each raw amount into the appropriate range bucket
        binned = defaultdict(int)
        for amount, count in counter.items():
            binned[get_bucket_label(amount)] += count

        counts = [binned.get(label, 0) for label in labels]

        fig.add_trace(go.Bar(
            x=labels,
            y=counts,
            name=address,
            marker_color=colors[i % len(colors)],
            opacity=1.0,
            hovertemplate='Base Bet: %{x} BTC<br>Count: %{y}<extra>' + address + '</extra>'
        ))

    # Build the annotation text: one line per address with key stats
    annotation_lines = []
    for address, stats in sorted(address_stats.items()):
        annotation_lines.append(
            f"{address} — "
            f"Streaks: {stats['total_streaks']} | "
            f"Most Common: {stats['most_common_bet']:.4f} BTC ({stats['most_common_count']}x)"
        )

    fig.update_layout(
        title=dict(
            text=f'Base Bet Amount Distribution — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Base Bet Amount (BTC)',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Count (log scale)',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            type='log',
            gridcolor='lightgrey',
            dtick=1          # one gridline per order of magnitude
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='stack',     # addresses stacked on top of each other per bucket
        legend=dict(
            title='Address',
            font=dict(color='black'),
            title_font=dict(color='black')
        ),
        height=500
    )

    # Place the per-address summary in the top-right corner above the chart
    fig.add_annotation(
        text='<br>'.join(annotation_lines),
        xref='paper', yref='paper',
        x=1.0, y=1.15,
        showarrow=False,
        align='right',
        font=dict(size=11, color='black'),
        bgcolor='white',
        bordercolor='lightgrey',
        borderwidth=1
    )

    path = os.path.join(output_dir, 'base_bet_histogram.html')
    fig.write_html(path)
    print(f"Base bet histogram saved to '{path}'.")


def plot_fee_match_mismatch_histogram(match_fees, mismatch_fees, strategy_name, output_dir):
    """
    Plots the distribution of transaction fees for matched vs mismatched bets.

    'Matched' means the server secret key was found on the expected date;
    'mismatched' means the algorithm had to look back to a prior key rotation.
    Overlaying both distributions shows whether higher-fee transactions (which
    clear faster) are more or less likely to hit a key-rotation boundary.
    Bars are overlaid (not stacked) so the shapes of both distributions remain
    visible. A log-scale Y axis handles the skewed fee distribution.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Fine-grained fee buckets at the low end where most transactions cluster
    buckets = [
        (0.0,   0.0005,        '0-0.0005'),
        (0.0005, 0.001,        '0.0005-0.001'),
        (0.001, 0.0015,        '0.001-0.0015'),
        (0.0015, 0.002,        '0.0015-0.002'),
        (0.002, 0.003,        '0.002-0.003'),
        (0.003, 0.004,         '0.003-0.004'),
        (0.004,  0.005,         '0.004-0.005'),
        (0.5,  float('inf'), '>0.005'),
    ]

    def get_bucket_label(fee):
        """Returns the display label for the fee range that contains fee."""
        for low, high, label in buckets:
            if low <= fee < high:
                return label
        return '>0.005'

    # Bin each fee value into its range for matched and mismatched separately
    match_buckets    = defaultdict(int)
    mismatch_buckets = defaultdict(int)

    for fee, count in match_fees.items():
        match_buckets[get_bucket_label(fee)] += count

    for fee, count in mismatch_fees.items():
        mismatch_buckets[get_bucket_label(fee)] += count

    labels          = [b[2] for b in buckets]
    match_counts    = [match_buckets.get(label, 0)    for label in labels]
    mismatch_counts = [mismatch_buckets.get(label, 0) for label in labels]

    # Totals used in the summary annotation
    total_matches    = sum(match_fees.values())
    total_mismatches = sum(mismatch_fees.values())
    total            = total_matches + total_mismatches

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=labels,
        y=match_counts,
        name='Match',
        marker_color='steelblue',
        opacity=1.0,
        hovertemplate='Fee: %{x} BTC<br>Count: %{y}<extra>Match</extra>'
    ))

    fig.add_trace(go.Bar(
        x=labels,
        y=mismatch_counts,
        name='Mismatch',
        marker_color='orangered',
        opacity=1.0,
        hovertemplate='Fee: %{x} BTC<br>Count: %{y}<extra>Mismatch</extra>'
    ))

    fig.update_layout(
        title=dict(
            text=f'Fee Distribution — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Fee Amount (BTC)',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Count (log scale)',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            type='log',
            gridcolor='lightgrey',
            dtick=1          # one gridline per order of magnitude
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='overlay',   # overlay (not stack) so both shapes stay visible
        legend=dict(
            title='Type',
            font=dict(color='black'),
            title_font=dict(color='black')
        ),
        height=500
    )

    # Summary counts in the top-right corner
    fig.add_annotation(
        text=(
            f"Total Bets: {total}<br>"
            f"Matched: {total_matches}<br>"
            f"Mismatched: {total_mismatches}"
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

    path = os.path.join(output_dir, 'fee_histogram.html')
    fig.write_html(path)
    print(f"Fee histogram saved to '{path}'.")

def plot_binomial_bet_graph(wallet_id, strategy_name, dice_address, results, path):
    """
    Simulates the expected win distribution for a wallet's bets under the null
    hypothesis (fair dice) and overlays the wallet's actual win count.

    Runs 1 000 binomial trials with n = total bets and p = house win probability
    for the given address, then plots a histogram of those simulated outcomes.
    A red dashed vertical line marks the wallet's actual win count so it can be
    compared visually against the simulated distribution — a line far in the tail
    indicates a statistically unusual win rate.
    """
    n         = results.total_win_loss  # total number of bets placed
    # Draw 1 000 samples from Binomial(n, p) to build the reference distribution
    simulated = np.random.default_rng().binomial(n, p=results.chance, size=1000)

    fig = px.histogram(
        x=simulated,
        title=f'Simulated Binomial Distribution on {dice_address} (n={n}, p={results.chance})'
    )

    fig.update_layout(xaxis_title="Number of Wins")

    # Mark the wallet's actual win count so it can be compared to the simulation
    fig.add_vline(
        x=results.total_wins,
        line_color='red',
        line_dash='dash',
        annotation_text=(
            f'Wins for Wallet : {wallet_id} using {strategy_name}\n'
            f'Wins : {results.total_wins} out of {n} Bets'
        )
    )

    fig.write_html(path)
