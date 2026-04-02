"""
bot_detection_plots.py
----------------------
Visualization functions for bot detection analysis:
- create_bot_or_human_histogram         — bot vs human wallet classification
- plot_bot_detection_overview           — stacked bar: bots in streaks only / bets only / both
- plot_consecutive_block_pos_histogram  — histogram of consecutive block position distances
- plot_block_height_distance_histogram  — histogram of block height distances between bets
"""

import os
import math
import plotly.graph_objects as go
from collections import Counter

def create_bot_or_human_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Two-bar chart: how many wallets were classified as bots vs humans.

    A wallet is flagged as a bot if is_bot_in_bets or is_bot_in_streaks is True.
    Sets are used to deduplicate wallets that appear under multiple dice addresses.
    """
    os.makedirs(output_dir, exist_ok=True)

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

    labels = ['<b>Human</b>', '<b>Bot</b>']
    values = [len(human_wallets), len(bot_wallets)]
    colors = ['steelblue', 'orangered']

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=labels,
        y=values,
        marker_color=colors,
        text=[f'<b>{v}</b>' for v in values],
        textposition='outside',
        textfont=dict(size=24, color='black'),
        hovertemplate='<b>%{x}</b><br>Count: %{y}<extra></extra>'
    ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Bot vs Human Wallets — {strategy_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Wallet Type</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            showgrid=False
        ),
        yaxis=dict(
            title='<b>Number of Wallets</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey'
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        height=600
    )

    fig.add_annotation(
        text=(
            f"<b>Total Wallets:</b> {total_wallets}<br>"
            f"<b>Human:</b> {len(human_wallets)} ({human_pct:.1f}%)<br>"
            f"<b>Bot:</b> {len(bot_wallets)} ({bot_pct:.1f}%)"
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

    html_path = os.path.join(output_dir, 'bot_vs_human.html')
    pdf_path = os.path.join(output_dir, 'bot_vs_human.pdf')
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Bot vs human graph saved as HTML and PDF to '{output_dir}'.")

def plot_bot_detection_overview(wallet_profiles, strategy_name, output_dir):
    """
    Grouped bar chart with four mutually exclusive categories:
    - Bots in Bets Only    : bot signal in general bets but not in streaks
    - Bots in Streaks Only : bot signal in streaks but not in general bets
    - Both                 : bot signal in both
    - Humans               : no bot signal detected
    """
    os.makedirs(output_dir, exist_ok=True)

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

    categories = ['<b>Bots in Bets Only</b>', '<b>Bots in Streaks Only</b>', '<b>Both</b>', '<b>Humans</b>']
    values = [bets_only, streaks_only, both, humans]
    colors = ['orangered', 'steelblue', 'purple', 'green']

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
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Bot Detection Overview — {strategy_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Category</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=20, color='black'),  # slightly scaled down to fit labels
        ),
        yaxis=dict(
            title='<b>Number of Wallets</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey'
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='group',
        legend=dict(
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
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

    html_path = os.path.join(output_dir, f'{strategy_name}_bot_detection_overview.html')
    pdf_path = os.path.join(output_dir, f'{strategy_name}_bot_detection_overview.pdf')
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Bot detection overview saved as HTML and PDF to '{output_dir}'.")

def plot_bot_human_heatmap(wallet_profiles, strategy_name, output_dir):
    """
    3x3 heatmap classifying wallets by overall betting behavior (Y axis)
    vs strategy streak behavior (X axis).

    Cell values are log10-scaled so a single massive outlier doesn't wash
    out the rest of the chart. Raw counts are displayed as text inside each cell.
    """
    matrix = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]

    def get_x_index(status):
        if status is True:
            return 0
        elif status is False:
            return 1
        elif status is None:
            return 2

    def get_y_index(status):
        if status is None:
            return 0
        elif status is False:
            return 1
        elif status is True:
            return 2

    for profile in wallet_profiles.values():
        y_idx = get_y_index(profile.is_bot_in_bets)
        x_idx = get_x_index(profile.is_bot_in_streaks)
        matrix[y_idx][x_idx] += 1

    z_matrix = [[math.log10(val + 1) for val in row] for row in matrix]

    y_labels = ['<b>All Bets: Insufficient</b>', '<b>All Bets: Human</b>', '<b>All Bets: Bot</b>']
    x_labels = ['<b>Streak Bets: Bot</b>', '<b>Streak Bets: Human</b>', '<b>Streak Bets: Insufficient</b>']

    fig = go.Figure(data=go.Heatmap(
        z=z_matrix,
        x=x_labels,
        y=y_labels,
        colorscale='Blues',
        text=matrix,
        texttemplate="<b>%{text}</b>",
        textfont=dict(size=24),
        hovertemplate="Overall: %{y}<br>Strategy: %{x}<br>Count: %{text}<extra></extra>",
        showscale=False,
        xgap=2,
        ygap=2
    ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>{strategy_name}: Human and Bot Classification</b>',
            font=dict(size=20, color='black')
        ),
        xaxis=dict(
            title='<b>Strategy Bets Classification (is_bot_in_streaks)</b>',
            title_font=dict(size=20, color='black'),
            tickfont=dict(size=18, color='black'),
        ),
        yaxis=dict(
            title='<b>General Bets Classification (is_bot_in_bets)</b>',
            title_font=dict(size=20, color='black'),
            tickfont=dict(size=18, color='black'),
            autorange='reversed'
        ),
        margin=dict(t=200, r=50),
        width=1000,
        height=800,
        plot_bgcolor='white',
        paper_bgcolor='white'
    )

    fig.update_xaxes(showline=True, linewidth=1, linecolor='black', mirror=True)
    fig.update_yaxes(showline=True, linewidth=1, linecolor='black', mirror=True)

    base_name = f'{strategy_name}_bot_human_heatmap'
    html_path = os.path.join(output_dir, f'{base_name}.html')
    pdf_path = os.path.join(output_dir, f'{base_name}.pdf')

    os.makedirs(output_dir, exist_ok=True)
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Saved bot/human heatmap as HTML and PDF to '{output_dir}'")

def plot_consecutive_block_pos_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Overlaid histogram of block position distances between consecutive bets,
    split by all bets vs streak bets.

    A spike at distance == 1 is the main bot signal — bets landing in adjacent
    positions within the same block don't happen by chance. Capped at 50 to
    keep the chart readable; the long tail beyond that isn't informative.
    """
    os.makedirs(output_dir, exist_ok=True)

    bets_distances = Counter()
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

    MAX_DISTANCE = 50

    all_distances = sorted(d for d in (set(bets_distances) | set(streak_distances)) if d <= MAX_DISTANCE)

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(d, 0) for d in all_distances],
        name='<b>All Bets</b>',
        marker_color='steelblue',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>All Bets</extra>'
    ))

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(d, 0) for d in all_distances],
        name='<b>Streak Bets</b>',
        marker_color='orangered',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>Streak Bets</extra>'
    ))

    total_bets = sum(bets_distances.values())
    total_streaks = sum(streak_distances.values())

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Block Position Distance Distribution — {strategy_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Block Position Distance</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=20, color='black'),
            dtick=1
        ),
        yaxis=dict(
            title='<b>Count</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey',
            type='log',
            dtick=1
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='overlay',
        legend=dict(
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
    )

    fig.add_annotation(
        text=(
            f"<b>All Bets Pairs:</b> {total_bets:,}<br>"
            f"<b>Streak Pairs:</b> {total_streaks:,}"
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

    html_path = os.path.join(output_dir, f'{strategy_name}_block_pos_distances.html')
    pdf_path = os.path.join(output_dir, f'{strategy_name}_block_pos_distances.pdf')
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Block position distance histogram saved as HTML and PDF to '{output_dir}'.")

def plot_block_height_distance_histogram(wallet_profiles, strategy_name, output_dir):
    """
    Overlaid histogram of block height distances between consecutive bets,
    split by all bets vs streak bets.

    Distance 0 = same block (same_block_bets). Distance 1 = consecutive blocks,
    typical of a bot that just missed landing in the same block. A long tail is
    the normal human pattern. Capped at 50 for the same reason as the block
    position chart.
    """
    os.makedirs(output_dir, exist_ok=True)

    bets_distances = Counter()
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

    MAX_DISTANCE = 50

    all_distances = sorted(d for d in (set(bets_distances) | set(streak_distances)) if d <= MAX_DISTANCE)

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[bets_distances.get(d, 0) for d in all_distances],
        name='<b>All Bets</b>',
        marker_color='steelblue',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>All Bets</extra>'
    ))

    fig.add_trace(go.Bar(
        x=all_distances,
        y=[streak_distances.get(d, 0) for d in all_distances],
        name='<b>Streak Bets</b>',
        marker_color='orangered',
        opacity=0.75,
        hovertemplate='Distance: %{x}<br>Count: %{y}<extra>Streak Bets</extra>'
    ))

    total_bets = sum(bets_distances.values())
    total_streaks = sum(streak_distances.values())

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Block Height Distance Distribution — {strategy_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Block Height Distance</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=20, color='black'),
            dtick=1
        ),
        yaxis=dict(
            title='<b>Count</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey',
            type='log',
            dtick=1
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='overlay',
        legend=dict(
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
    )

    fig.add_annotation(
        text=(
            f"<b>All Bets Pairs:</b> {total_bets:,}<br>"
            f"<b>Streak Pairs:</b> {total_streaks:,}"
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

    html_path = os.path.join(output_dir, f'{strategy_name}_block_height_distances.html')
    pdf_path = os.path.join(output_dir, f'{strategy_name}_block_height_distances.pdf')
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Block height distance histogram saved as HTML and PDF to '{output_dir}'.")