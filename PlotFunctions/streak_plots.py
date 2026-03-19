"""
streak_plots.py
---------------
Visualization functions for streak-based analysis:
- plot_streak_length_histogram  — streak length distribution per address
- plot_streaks_outcome_summary    — ended win/loss and net profit/loss
"""

import os
from collections import Counter, defaultdict
import plotly.graph_objects as go


def plot_streak_length_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Produces one bar chart per dice address showing how many streaks existed
    at each possible length (number of bets in the streak).

    Helps identify whether players tend to have short or long betting streaks,
    and whether that distribution differs across dice addresses. A log-scale
    Y axis is used because short streaks vastly outnumber long ones. Only stats
    objects that carry a streak_history attribute are considered, so this
    function is safe to call with visit_stats as well as streak_stats.

    The annotation panel shows total streak count, mean length, and max length
    for each address.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Collect raw streak lengths grouped by dice address across all wallets
    buckets = defaultdict(list)

    for wallet_id, profile in wallet_profiles.items():
        for dice_address, stats in profile._active_stats.items():
            # Skip stats objects that have no streak history (e.g. visit_stats)
            if not hasattr(stats, 'streak_history'):
                continue
            for streak in stats.streak_history:
                buckets[dice_address].append(len(streak))

    # Produce one histogram per address
    for dice_address, lengths in buckets.items():

        if not lengths:
            continue

        total_streaks = len(lengths)
        avg_length    = sum(lengths) / total_streaks
        max_length    = max(lengths)

        # Count how many streaks exist at each distinct length
        length_counts  = Counter(lengths)
        sorted_lengths = sorted(length_counts.keys())

        fig = go.Figure(go.Bar(
            x=sorted_lengths,
            y=[length_counts[l] for l in sorted_lengths],
            marker_color='steelblue',
            hovertemplate='Streak Length: %{x}<br>Count: %{y}<extra></extra>'
        ))

        fig.update_layout(
            title=dict(
                text=f'{strategy_name} — Streak Length Distribution<br>{dice_address}',
                font=dict(size=16, color='black')
            ),
            xaxis=dict(
                title='Streak Length (number of bets)',
                title_font=dict(color='black'),
                tickfont=dict(color='black'),
            ),
            yaxis=dict(
                title='Number of Streaks',
                title_font=dict(color='black'),
                tickfont=dict(color='black'),
                type='log',
                gridcolor='lightgrey',
                dtick=1      # one gridline per order of magnitude
            ),
            plot_bgcolor='white',
            paper_bgcolor='white',
            bargap=0.1,
            showlegend=False,
            height=500
        )

        # Summary annotation in the top-right corner
        fig.add_annotation(
            text=(
                f"Total Streaks: {total_streaks}<br>"
                f"Avg Streak Length: {avg_length:.2f}<br>"
                f"Max Streak Length: {max_length}"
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

        histogram_path = os.path.join(output_dir, f'{strategy_name}_{dice_address}_streak_length_histogram.html')
        fig.write_html(histogram_path)
        print(f"Histogram saved to '{histogram_path}'.")


def plot_streaks_outcome_summary(wallet_profiles, strategy_name, output_dir):
    """
    Produces a single stacked bar chart with four groups on the X axis,
    one bar per dice address stacked within each group:

      - Ended Win   — streaks whose final bet was a win
      - Ended Loss  — streaks whose final bet was a loss
      - Net Profit  — streaks that ended with a positive BTC balance
      - Net Loss    — streaks that ended with a negative BTC balance

    The distinction between 'Ended Win/Loss' and 'Net Profit/Loss' is important:
    a streak can end on a winning bet yet still be net negative if earlier losses
    were large enough, and vice versa. Showing both pairs together highlights
    that discrepancy at a glance. Bars are stacked so totals across addresses
    are immediately visible while per-address breakdowns remain readable via
    the legend and hover tooltips.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Accumulate outcome counts per dice address across all wallet profiles
    address_ended_win  = defaultdict(int)
    address_ended_loss = defaultdict(int)
    address_profit     = defaultdict(int)
    address_loss       = defaultdict(int)

    for wallet_id, profile in wallet_profiles.items():
        for address, stats in profile.streak_stats.items():
            address_ended_win[address]  += stats.streaks_ended_with_win
            address_ended_loss[address] += stats.streaks_ended_with_loss
            address_profit[address]     += stats.streaks_with_profit
            address_loss[address]       += stats.streaks_with_loss

    sorted_addresses = sorted(address_profit.keys())
    # Cycle through this palette when there are more addresses than colours
    colors = ['steelblue', 'orangered', 'green', 'purple', 'gold']

    fig = go.Figure()

    # One trace per address so the legend can identify each colour slice
    for i, address in enumerate(sorted_addresses):
        fig.add_trace(go.Bar(
            x=['Ended Win', 'Ended Loss', 'Net Profit', 'Net Loss'],
            y=[
                address_ended_win[address],
                address_ended_loss[address],
                address_profit[address],
                address_loss[address]
            ],
            name=address,
            marker_color=colors[i % len(colors)],
            opacity=1.0,
            hovertemplate='%{x}<br>Count: %{y}<extra>' + address + '</extra>'
        ))

    fig.update_layout(
        title=dict(
            text=f'Streak Outcome Summary — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Outcome',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Number of Streaks',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey'
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='stack',     # addresses stacked so cross-address totals are clear
        legend=dict(
            title='Address',
            font=dict(color='black'),
            title_font=dict(color='black')
        ),
        height=500
    )

    path = os.path.join(output_dir, 'streaks_outcome_summary.html')
    fig.write_html(path)
    print(f"Streak outcome summary saved to '{path}'.")