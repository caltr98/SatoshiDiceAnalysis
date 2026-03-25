"""
bot_detection_plots.py
----------------------
Visualization functions for bot detection analysis:
- create_bot_or_human_histogram — bot vs human wallet classification
- plot_bot_detection_overview        — stacked bar: bots in streaks only / bets only / both
- plot_consecutive_block_pos_histogram  — histogram of consecutive block position distances
- plot_block_height_distance_histogram  — histogram of block height distances between bets
"""

import os
import plotly.graph_objects as go
from collections import Counter

def create_bot_or_human_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Produces a two-bar chart showing how many wallets were classified as bots
    versus humans across all analyzed profiles.

    A wallet is flagged as a bot if any of its streak_stats entries has
    is_bot=True. The is_bot flag is set upstream by the strategy's analyze
    method, typically based on same-block bet ratio and low standard deviation
    of time between bets. A wallet is counted only once regardless of how many
    dice addresses it played, using sets to deduplicate. Count labels are
    displayed above each bar and a summary annotation shows the percentage
    split.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Use sets to ensure each wallet is counted once even if it spans
    # multiple dice addresses, each with its own streak_stats entry
    bot_wallets   = set()
    human_wallets = set()

    # in create_bot_or_human_histogram
    for wallet_id, profile in wallet_profiles.items():
        if profile.is_bot_in_bets or profile.is_bot_in_streaks:
            bot_wallets.add(wallet_id)
        else:
            human_wallets.add(wallet_id)

    total_wallets = len(bot_wallets) + len(human_wallets)
    # Guard against empty profiles to avoid ZeroDivisionError
    bot_pct   = len(bot_wallets)   / total_wallets * 100 if total_wallets > 0 else 0
    human_pct = len(human_wallets) / total_wallets * 100 if total_wallets > 0 else 0

    labels = ['Human', 'Bot']
    values = [len(human_wallets), len(bot_wallets)]
    colors = ['steelblue', 'orangered']

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=labels,
        y=values,
        marker_color=colors,
        text=values,
        textposition='outside',    # count labels float above each bar
        textfont=dict(size=14, color='black'),
        hovertemplate='%{x}<br>Count: %{y}<extra></extra>'
    ))

    fig.update_layout(
        title=dict(
            text=f'Bot vs Human Wallets — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Wallet Type',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            showgrid=False
        ),
        yaxis=dict(
            title='Number of Wallets',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey'
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        height=400
    )

    # Summary annotation with counts and percentage split
    fig.add_annotation(
        text=(
            f"Total Wallets: {total_wallets}<br>"
            f"Human: {len(human_wallets)} ({human_pct:.1f}%)<br>"
            f"Bot: {len(bot_wallets)} ({bot_pct:.1f}%)"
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

    path = os.path.join(output_dir, 'bot_vs_human.html')
    fig.write_html(path)
    print(f"Bot vs human graph saved to '{path}'.")

def plot_bot_detection_overview(wallet_profiles, strategy_name, output_dir):
    """
    Produces a grouped bar chart with four mutually exclusive categories:
    - Bots in Bets Only   : bot signal in general bets but not in streaks
    - Bots in Streaks Only: bot signal in streaks but not in general bets
    - Both                : bot signal in both
    - Humans              : no bot signal detected
    """
    os.makedirs(output_dir, exist_ok=True)

    streaks_only = 0
    bets_only    = 0
    both         = 0
    humans       = 0

    for profile in wallet_profiles.values():
        in_streaks = profile.is_bot_in_streaks
        in_bets    = profile.is_bot_in_bets

        if in_streaks and in_bets:
            both += 1
        elif in_streaks:
            streaks_only += 1
        elif in_bets:
            bets_only += 1
        else:
            humans += 1

    total_wallets = len(wallet_profiles)
    total_bots    = streaks_only + bets_only + both

    categories = ['Bots in Bets Only', 'Bots in Streaks Only', 'Both', 'Humans']
    values     = [bets_only, streaks_only, both, humans]
    colors     = ['orangered', 'steelblue', 'purple', 'green']

    fig = go.Figure()

    for category, value, color in zip(categories, values, colors):
        fig.add_trace(go.Bar(
            x=[category],
            y=[value],
            name=category,
            marker_color=color,
            hovertemplate=f'{category}: %{{y}}<extra></extra>'
        ))

    fig.update_layout(
        title=dict(
            text=f'Bot Detection Overview — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Category',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Number of Wallets',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey'
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='group',
        legend=dict(font=dict(color='black')),
        height=500
    )

    fig.add_annotation(
        text=(
            f"Total Wallets: {total_wallets}<br>"
            f"Total Bots: {total_bots}<br>"
            f"Bots in Bets Only: {bets_only}<br>"
            f"Bots in Streaks Only: {streaks_only}<br>"
            f"Both: {both}<br>"
            f"Humans: {humans}"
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

    path = os.path.join(output_dir, f'{strategy_name}_bot_detection_overview.html')
    fig.write_html(path)
    print(f"Bot detection overview saved to '{path}'.")


def plot_consecutive_block_pos_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Aggregates block_pos_distances across all wallets and both visit_stats and
    streak_stats, then plots them as two overlaid histograms (one per source)
    so the distributions can be compared directly.

    A sharp spike at distance == 1 relative to higher distances is the primary
    bot signal — it means consecutive bets consistently land adjacent to one
    another inside the same block, which is near-impossible by chance.
    """
    os.makedirs(output_dir, exist_ok=True)

    bets_distances   = Counter()
    streak_distances = Counter()

    for profile in wallet_profiles.values():
        for stats in profile.visit_stats.values():
            if hasattr(stats, 'block_pos_distances'):
                bets_distances.update(stats.block_pos_distances)

        for stats in profile.streak_stats.values():
            streak_distances.update(stats.block_pos_distances)

    if not bets_distances and not streak_distances:
        print("No block position distance data to plot.")
        return

    MAX_DISTANCE = 50  # anything beyond this is noise for bot detection purposes

    all_distances = sorted(
        d for d in (set(bets_distances) | set(streak_distances))
        if d <= MAX_DISTANCE
    )

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(d, 0) for d in all_distances],
        name='All Bets',
        marker_color='steelblue',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>All Bets</extra>'
    ))

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(d, 0) for d in all_distances],
        name='Streak Bets',
        marker_color='orangered',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>Streak Bets</extra>'
    ))

    total_bets   = sum(bets_distances.values())
    total_streaks = sum(streak_distances.values())

    fig.update_layout(
        title=dict(
            text=f'Block Position Distance Distribution — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Block Position Distance',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            dtick=1
        ),
        yaxis=dict(
            title='Count',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey',
            type='log',
            dtick=1
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='overlay',
        legend=dict(font=dict(color='black')),
        height=500
    )

    fig.add_annotation(
        text=(
            f"All Bets Pairs: {total_bets:,}<br>"
            f"Streak Pairs: {total_streaks:,}"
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

    path = os.path.join(output_dir, f'{strategy_name}_block_pos_distances.html')
    fig.write_html(path)
    print(f"Block position distance histogram saved to '{path}'.")


def plot_block_height_distance_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Aggregates block_height_distances across all wallets and both visit_stats
    and streak_stats, then plots them as two overlaid bars.

    Distance == 0 means both bets landed in the same block (same_block_bets).
    Distance == 1 means consecutive blocks — typical for a fast bot that just
    missed the same block. A long tail of high distances is the normal human
    pattern where many blocks pass between bets.
    """
    os.makedirs(output_dir, exist_ok=True)

    bets_distances   = Counter()
    streak_distances = Counter()

    for profile in wallet_profiles.values():
        for stats in profile.visit_stats.values():
            if hasattr(stats, 'block_height_distances'):
                bets_distances.update(stats.block_height_distances)

        for stats in profile.streak_stats.values():
            streak_distances.update(stats.block_height_distances)

    if not bets_distances and not streak_distances:
        print("No block height distance data to plot.")
        return

    # Avoids too many buckets in the x-axis, which are not useful to visualize for our analysis
    MAX_DISTANCE = 50

    all_distances = sorted(
        d for d in (set(bets_distances) | set(streak_distances))
        if d <= MAX_DISTANCE
    )

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(d, 0) for d in all_distances],
        name='All Bets',
        marker_color='steelblue',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>All Bets</extra>'
    ))

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(d, 0) for d in all_distances],
        name='Streak Bets',
        marker_color='orangered',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>Streak Bets</extra>'
    ))

    total_bets   = sum(bets_distances.values())
    total_streaks = sum(streak_distances.values())

    fig.update_layout(
        title=dict(
            text=f'Block Height Distance Distribution — {strategy_name}',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Block Height Distance',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            dtick=1
        ),
        yaxis=dict(
            title='Count',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey',
            type='log',
            dtick=1
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='overlay',
        legend=dict(font=dict(color='black')),
        height=500
    )

    fig.add_annotation(
        text=(
            f"All Bets Pairs: {total_bets:,}<br>"
            f"Streak Pairs: {total_streaks:,}"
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

    path = os.path.join(output_dir, f'{strategy_name}_block_height_distances.html')
    fig.write_html(path)
    print(f"Block height distance histogram saved to '{path}'.")