"""
timing_plots.py
---------------
Visualization functions for timing and bot detection analysis:
- create_bot_or_human_histogram — bot vs human wallet classification
"""

import os
import plotly.graph_objects as go
from collections import Counter, defaultdict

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
        if profile.is_bot:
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