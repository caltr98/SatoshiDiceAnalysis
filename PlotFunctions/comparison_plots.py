"""
comparison_plots.py
-------------------
Visualization functions for cross-strategy and cross-wallet comparisons:
- plot_strategy_winrate_comparison — win rate comparison across strategies
- plot_wallet_winrates             — win rate per wallet per address
- plot_strategy_streak_outcomes    — profitable vs losing streaks per strategy
- plot_winrate_vs_strategy         — scatter of general win rate vs strategy win rate
"""

import os
import sqlite3
import plotly.graph_objects as go
from collections import defaultdict

def plot_strategy_winrate_comparison(strategy_results, output_dir):
    """
    Grouped bar chart comparing win rates across strategies and dice addresses.

    Each strategy gets one group of bars (one bar per address), so you can see
    both which strategy performs best and whether there's a consistent gap
    between addresses.

    Expected shape of strategy_results:
        {
            'Martingale': {
                '1dice97...': {'win_rate': 0.63, 'wins': 1234, 'losses': 567, 'total_bets': 1801},
                ...
            },
            ...
        }
    """
    os.makedirs(output_dir, exist_ok=True)

    strategies = list(strategy_results.keys())
    bold_strategies = [f'<b>{s}</b>' for s in strategies]
    addresses = list(next(iter(strategy_results.values())).keys())
    colors = ['orangered', 'steelblue']

    fig = go.Figure()

    for i, address in enumerate(addresses):

        short_address = f"{address[:8]}..."

        customdata = []
        for s in strategies:
            data = strategy_results[s].get(address, {})
            customdata.append([
                data.get('total_bets', 0),
                data.get('wins', 0),
                data.get('losses', 0)
            ])

        fig.add_trace(go.Bar(
            x=bold_strategies,
            y=[strategy_results[s].get(address, {}).get('win_rate', 0) * 100 for s in strategies],
            name=f'<b>{short_address}</b>',
            marker_color=colors[i % len(colors)],
            customdata=customdata,
            hovertemplate=(
                    '%{x}<br>'
                    'Win Rate: %{y:.2f}%<br>'
                    'Total Bets: %{customdata[0]}<br>'
                    'Wins: %{customdata[1]}<br>'
                    'Losses: %{customdata[2]}'
                    '<extra>' + short_address + '</extra>'
            )
        ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text='<b>Win Rate Comparison by Strategy</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Strategy</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
        ),
        yaxis=dict(
            title='<b>Win Rate (%)</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey',
            range=[0, 100]
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='group',
        legend=dict(
            title='<b>Address</b>',
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
    )

    html_path = os.path.join(output_dir, 'strategy_winrate_comparison.html')
    pdf_path = os.path.join(output_dir, 'strategy_winrate_comparison.pdf')
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Strategy win rate comparison saved as HTML and PDF to '{output_dir}'.")


def plot_wallet_winrates(wallet_profiles, strategy_name, output_dir):
    """
    One bar chart per dice address showing every qualifying wallet's win rate.
    A dashed horizontal line marks the house expected win probability so
    outliers are immediately visible.

    Wallets with fewer than 50 strategy bets are skipped — too noisy to be
    meaningful. Expected win probability is pulled from my_wallet_data.db.
    """
    os.makedirs(output_dir, exist_ok=True)

    address_data = defaultdict(lambda: {
        'wallet_ids': [],
        'win_rates': [],
        'total_bets': [],
        'wins': [],
        'losses': []
    })

    for wallet_id, profile in wallet_profiles.items():
        for address, stats in profile._active_stats.items():
            total_bets = stats.total_win_loss
            if total_bets < 50:
                continue
            win_rate = stats.total_wins / total_bets * 100
            address_data[address]['wallet_ids'].append(wallet_id[:12])
            address_data[address]['win_rates'].append(win_rate)
            address_data[address]['total_bets'].append(total_bets)
            address_data[address]['wins'].append(stats.total_wins)
            address_data[address]['losses'].append(stats.total_losses)

    conn = sqlite3.connect('my_wallet_data.db')
    cur = conn.cursor()

    for address, data in sorted(address_data.items()):

        short_address = f"{address[:8]}..."

        if not data['wallet_ids']:
            continue

        fig = go.Figure()

        bold_wallet_ids = [f'<b>{w}</b>' for w in data['wallet_ids']]

        fig.add_trace(go.Bar(
            x=bold_wallet_ids,
            y=data['win_rates'],
            marker_color='steelblue',
            customdata=list(zip(data['total_bets'], data['wins'], data['losses'])),
            hovertemplate=(
                'Wallet: %{x}<br>'
                'Win Rate: %{y:.2f}%<br>'
                'Total Bets: %{customdata[0]}<br>'
                'Wins: %{customdata[1]}<br>'
                'Losses: %{customdata[2]}'
                '<extra></extra>'
            )
        ))

        cur.execute("SELECT chance FROM dice_chances WHERE address = ?", (address,))
        row = cur.fetchone()

        if row:
            fig.add_hline(
                y=row[0] * 100,
                line_dash='dash',
                line_color='orangered',
                annotation_text=f'<b>Expected ({row[0]:.2%})</b>',
                annotation_font_color='black',
                annotation_font_size=20
            )

        total_wallets = len(data['wallet_ids'])
        avg_winrate = sum(data['win_rates']) / total_wallets if total_wallets > 0 else 0

        fig.update_layout(
            font=dict(size=18, color='black'),
            title=dict(
                text=f'<b>Win Rate per Wallet — {strategy_name} — {short_address}</b>',
                font=dict(size=28, color='black')
            ),
            xaxis=dict(
                title='<b>Wallet ID</b>',
                title_font=dict(size=28, color='black'),
                tickfont=dict(size=20, color='black'),  # slightly smaller to fit angled labels
                tickangle=45
            ),
            yaxis=dict(
                title='<b>Win Rate (%)</b>',
                title_font=dict(size=28, color='black'),
                tickfont=dict(size=24, color='black'),
                gridcolor='lightgrey',
                range=[0, 100]
            ),
            margin=dict(t=200, r=50),
            plot_bgcolor='white',
            paper_bgcolor='white',
            showlegend=False,
            height=600
        )

        fig.add_annotation(
            text=(
                f"<b>Total Wallets:</b> {total_wallets}<br>"
                f"<b>Avg Win Rate:</b> {avg_winrate:.2f}%"
            ),
            xref='paper', yref='paper',
            x=0.98, y=0.98,
            xanchor='right',
            yanchor='bottom',
            showarrow=False,
            align='right',
            font=dict(size=24, color='black'),
            bgcolor='white',
            bordercolor='black',
            borderwidth=2
        )

        html_path = os.path.join(output_dir, f'wallet_winrates_{address}.html')
        pdf_path = os.path.join(output_dir, f'wallet_winrates_{address}.pdf')
        fig.write_html(html_path)
        fig.write_image(pdf_path, width=1920, height=1080)
        print(f"Wallet win rates for {address} saved as HTML and PDF.")

    conn.close()


def plot_strategy_streak_outcomes(streak_outcome_results, output_dir):
    """
    Grouped bar chart comparing profitable vs losing streak counts per strategy
    across all dice addresses.

    X-axis labels are pairs of (address_prefix + Profit / Loss), so for two
    addresses there are four groups.

    Shape of streak_outcome_results:
        {
            'Martingale': {
                '1dice97...': {
                    'streaks_profit': 120,
                    'streaks_loss':   80,
                    'total_streaks':  200
                },
                ...
            },
            ...
        }
    """
    os.makedirs(output_dir, exist_ok=True)

    strategies = list(streak_outcome_results.keys())
    addresses = list(next(iter(streak_outcome_results.values())).keys())
    colors = ['purple', 'red', 'green']

    bold_x_labels = []
    for addr in addresses:
        bold_x_labels.append(f'<b>{addr[:8]}... Profit</b>')
        bold_x_labels.append(f'<b>{addr[:8]}... Loss</b>')

    fig = go.Figure()

    for j, strategy in enumerate(strategies):
        y_values = []
        customdata = []

        for addr in addresses:
            data = streak_outcome_results[strategy].get(addr, {})
            profit = data.get('streaks_profit', 0)
            loss = data.get('streaks_loss', 0)
            total = data.get('total_streaks', 0)

            y_values.append(profit)
            y_values.append(loss)
            customdata.append([total, loss])
            customdata.append([total, profit])

        fig.add_trace(go.Bar(
            x=bold_x_labels,
            y=y_values,
            name=f'<b>{strategy}</b>',
            marker_color=colors[j % len(colors)],
            customdata=customdata,
            hovertemplate=(
                    '%{x}<br>'
                    'Count: %{y}<br>'
                    'Total Streaks: %{customdata[0]}<br>'
                    'Other: %{customdata[1]}'
                    '<extra>' + strategy + '</extra>'
            )
        ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text='<b>Streak Outcomes by Strategy</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Address — Outcome</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=20, color='black'),  # slightly smaller for the paired labels
        ),
        yaxis=dict(
            title='<b>Number of Streaks (log scale)</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey',
            type='log',
            dtick=1
        ),
        margin=dict(t=200, r=50),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='group',
        legend=dict(
            title='<b>Strategy</b>',
            font=dict(size=24, color='black'),
            title_font=dict(size=24, color='black')
        ),
        height=600
    )

    html_path = os.path.join(output_dir, 'strategy_streak_outcomes.html')
    pdf_path = os.path.join(output_dir, 'strategy_streak_outcomes.pdf')
    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Strategy streak outcomes saved as HTML and PDF to '{output_dir}'.")


def plot_winrate_vs_strategy(general_winrates, strategy_winrates, strategy_name, addresses, output_dir):
    """
    One scatter plot per dice address: general win rate (X) vs strategy win rate (Y).

    The dashed diagonal is y = x — points above it mean the wallet performs better
    during strategy streaks than it does overall, and vice versa. Only wallets
    present in both dicts are plotted so every point is a paired comparison.
    """
    os.makedirs(output_dir, exist_ok=True)

    colors = ['steelblue', 'orangered']

    for i, address in enumerate(addresses):

        short_address = f"{address[:8]}..."

        general = []
        strategy = []
        wallet_ids = []

        for (wallet_id, addr), wr in general_winrates.items():
            if addr == address and (wallet_id, addr) in strategy_winrates:
                general.append(wr * 100)
                strategy.append(strategy_winrates[(wallet_id, addr)] * 100)
                wallet_ids.append(wallet_id[:12])

        if not general:
            continue

        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=[0, 100],
            y=[0, 100],
            mode='lines',
            line=dict(color='grey', dash='dash', width=3),
            name='<b>Equal Win Rate</b>',
            hoverinfo='skip'
        ))

        fig.add_trace(go.Scatter(
            x=general,
            y=strategy,
            mode='markers',
            marker=dict(color=colors[i % len(colors)], size=10),
            text=wallet_ids,
            hovertemplate=(
                    'Wallet: <b>%{text}</b><br>'
                    'General Win Rate: %{x:.2f}%<br>'
                    f'{strategy_name} Win Rate: ' + '%{y:.2f}%'
                                                    '<extra></extra>'
            ),
            name=f'<b>{short_address}</b>'
        ))

        fig.update_layout(
            font=dict(size=18, color='black'),
            title=dict(
                text=f'<b>General Win Rate vs {strategy_name} Win Rate<br>{short_address}</b>',
                font=dict(size=28, color='black')
            ),
            xaxis=dict(
                title='<b>General Win Rate (%)</b>',
                title_font=dict(size=28, color='black'),
                tickfont=dict(size=24, color='black'),
                gridcolor='lightgrey',
                range=[0, 100]
            ),
            yaxis=dict(
                title=f'<b>{strategy_name} Win Rate (%)</b>',
                title_font=dict(size=28, color='black'),
                tickfont=dict(size=24, color='black'),
                gridcolor='lightgrey',
                range=[0, 100]
            ),
            margin=dict(t=200, r=50),
            plot_bgcolor='white',
            paper_bgcolor='white',
            legend=dict(
                font=dict(size=24, color='black')
            ),
            height=600
        )

        html_path = os.path.join(output_dir, f'winrate_vs_strategy_{address}.html')
        pdf_path = os.path.join(output_dir, f'winrate_vs_strategy_{address}.pdf')
        fig.write_html(html_path)
        fig.write_image(pdf_path, width=1920, height=1080)
        print(f"Win rate vs strategy graph for {address} saved as HTML and PDF.")