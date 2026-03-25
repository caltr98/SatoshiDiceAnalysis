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
    Produces a grouped bar chart comparing win rates across strategies and
    dice addresses in a single view.

    Each strategy gets one group of bars (one bar per address), making it easy
    to see both which strategy performs best and whether there is a consistent
    difference between addresses.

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
    # Infer the address list from the first strategy entry
    addresses  = list(next(iter(strategy_results.values())).keys())
    colors     = ['orangered', 'steelblue']

    fig = go.Figure()

    for i, address in enumerate(addresses):

        # Pack extra hover data (total bets, wins, losses) alongside each bar
        customdata = []
        for s in strategies:
            data = strategy_results[s].get(address, {})
            customdata.append([
                data.get('total_bets', 0),
                data.get('wins',       0),
                data.get('losses',     0)
            ])

        fig.add_trace(go.Bar(
            x=strategies,
            y=[strategy_results[s].get(address, {}).get('win_rate', 0) * 100 for s in strategies],
            name=address,
            marker_color=colors[i % len(colors)],
            customdata=customdata,
            hovertemplate=(
                '%{x}<br>'
                'Win Rate: %{y:.2f}%<br>'
                'Total Bets: %{customdata[0]}<br>'
                'Wins: %{customdata[1]}<br>'
                'Losses: %{customdata[2]}'
                '<extra>' + address + '</extra>'
            )
        ))

    fig.update_layout(
        title=dict(
            text='Win Rate Comparison by Strategy',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Strategy',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Win Rate (%)',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey',
            range=[0, 100]
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='group',     # one cluster of bars per strategy, grouped by address
        legend=dict(
            title='Address',
            font=dict(color='black'),
            title_font=dict(color='black')
        ),
        height=500
    )

    path = os.path.join(output_dir, 'strategy_winrate_comparison.html')
    fig.write_html(path)
    print(f"Strategy win rate comparison saved to '{path}'.")


def plot_wallet_winrates(wallet_profiles, strategy_name, output_dir):
    """
    Produces one bar chart per dice address showing every qualifying wallet's
    win rate as an individual bar. A dashed horizontal line marks the house
    expected win probability for that address so outliers are immediately visible.

    Wallets with fewer than 50 strategy bets are excluded to avoid noise from
    small sample sizes. Wallet IDs are truncated to 12 characters for readability.

    Requires a local 'my_wallet_data.db' SQLite database to look up the expected
    win probability (chance) for each address.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Collect per-address data from all wallet profiles
    address_data = defaultdict(lambda: {
        'wallet_ids': [],
        'win_rates':  [],
        'total_bets': [],
        'wins':       [],
        'losses':     []
    })

    for wallet_id, profile in wallet_profiles.items():
        for address, stats in profile._active_stats.items():
            total_bets = stats.total_win_loss
            # Skip wallets with too few bets to be statistically meaningful
            if total_bets < 50:
                continue
            win_rate = stats.total_wins / total_bets * 100
            address_data[address]['wallet_ids'].append(wallet_id[:12])
            address_data[address]['win_rates'].append(win_rate)
            address_data[address]['total_bets'].append(total_bets)
            address_data[address]['wins'].append(stats.total_wins)
            address_data[address]['losses'].append(stats.total_losses)

    # Open DB connection once and reuse it across all address plots
    conn = sqlite3.connect('my_wallet_data.db')
    cur  = conn.cursor()

    for address, data in sorted(address_data.items()):

        if not data['wallet_ids']:
            continue

        fig = go.Figure()

        fig.add_trace(go.Bar(
            x=data['wallet_ids'],
            y=data['win_rates'],
            marker_color='steelblue',
            # Zip bet counts and outcomes so hover shows full detail per bar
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

        # Overlay the theoretical expected win rate as a dashed reference line
        cur.execute("SELECT chance FROM dice_chances WHERE address = ?", (address,))
        row = cur.fetchone()

        if row:
            fig.add_hline(
                y=row[0] * 100,
                line_dash='dash',
                line_color='orangered',
                annotation_text=f'Expected ({row[0]:.2%})',
                annotation_font_color='black',
                annotation_font_size=11
            )

        total_wallets = len(data['wallet_ids'])
        avg_winrate   = sum(data['win_rates']) / total_wallets if total_wallets > 0 else 0

        fig.update_layout(
            title=dict(
                text=f'Win Rate per Wallet — {strategy_name} — {address}',
                font=dict(size=16, color='black')
            ),
            xaxis=dict(
                title='Wallet ID',
                title_font=dict(color='black'),
                tickfont=dict(color='black'),
                tickangle=45       # angled labels avoid overlap for long wallet IDs
            ),
            yaxis=dict(
                title='Win Rate (%)',
                title_font=dict(color='black'),
                tickfont=dict(color='black'),
                gridcolor='lightgrey',
                range=[0, 100]
            ),
            plot_bgcolor='white',
            paper_bgcolor='white',
            showlegend=False,
            height=500
        )

        # Summary annotation in the top-right corner
        fig.add_annotation(
            text=(
                f"Total Wallets: {total_wallets}<br>"
                f"Avg Win Rate: {avg_winrate:.2f}%"
            ),
            xref='paper', yref='paper',
            x=0.98, y=0.98,
            showarrow=False,
            align='right',
            font=dict(size=12, color='black'),
            bgcolor='white',
            bordercolor='lightgrey',
            borderwidth=1
        )

        path = os.path.join(output_dir, f'wallet_winrates_{address}.html')
        fig.write_html(path)
        print(f"Wallet win rates saved to '{path}'.")

    conn.close()


def plot_strategy_streak_outcomes(streak_outcome_results, output_dir):
    """
    Produces a grouped bar chart comparing profitable vs losing streak counts
    for each strategy across all dice addresses.

    X-axis labels are pairs of (address_prefix + Profit / Loss), so for two
    addresses there are four groups. Each strategy occupies one bar per group,
    making it straightforward to compare how often each system ends a streak
    in profit vs loss.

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
    # Infer the address list from the first strategy entry
    addresses  = list(next(iter(streak_outcome_results.values())).keys())
    colors     = ['purple', 'red', 'green']

    # Build paired X labels: one Profit and one Loss entry per address
    x_labels = []
    for addr in addresses:
        x_labels.append(f'{addr[:8]}... Profit')
        x_labels.append(f'{addr[:8]}... Loss')

    fig = go.Figure()

    for j, strategy in enumerate(strategies):

        y_values   = []
        customdata = []

        for addr in addresses:
            data   = streak_outcome_results[strategy].get(addr, {})
            profit = data.get('streaks_profit', 0)
            loss   = data.get('streaks_loss',   0)
            total  = data.get('total_streaks',  0)

            # Append profit bar then loss bar, matching the paired x_labels order
            y_values.append(profit)
            y_values.append(loss)
            # customdata[1] holds the "other" value for cross-reference in hover
            customdata.append([total, loss])
            customdata.append([total, profit])

        fig.add_trace(go.Bar(
            x=x_labels,
            y=y_values,
            name=strategy,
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
        title=dict(
            text='Streak Outcomes by Strategy',
            font=dict(size=16, color='black')
        ),
        xaxis=dict(
            title='Address — Outcome',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
        ),
        yaxis=dict(
            title='Number of Streaks (log scale)',
            title_font=dict(color='black'),
            tickfont=dict(color='black'),
            gridcolor='lightgrey',
            type='log',
            dtick=1
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        barmode='group',     # one bar per strategy per x-label group
        legend=dict(
            title='Strategy',
            font=dict(color='black'),
            title_font=dict(color='black')
        ),
        height=500
    )

    path = os.path.join(output_dir, 'strategy_streak_outcomes.html')
    fig.write_html(path)
    print(f"Strategy streak outcomes saved to '{path}'.")


def plot_winrate_vs_strategy(general_winrates, strategy_winrates, strategy_name, addresses, output_dir):
    """
    Produces one scatter plot per dice address comparing each wallet's overall
    win rate (X axis) against its strategy-filtered win rate (Y axis).

    A dashed diagonal reference line (y = x) represents equal performance —
    points above the line indicate wallets that win more often when using the
    strategy than they do across all their bets, and vice versa.

    Both input dicts are keyed by (wallet_id, address) tuples. Only wallets
    present in both dicts are plotted so that the comparison is always paired.
    """
    os.makedirs(output_dir, exist_ok=True)

    colors = ['steelblue', 'orangered']

    for i, address in enumerate(addresses):

        # Collect paired (general, strategy) win rates for wallets at this address
        general    = []
        strategy   = []
        wallet_ids = []

        for (wallet_id, addr), wr in general_winrates.items():
            if addr == address and (wallet_id, addr) in strategy_winrates:
                general.append(wr * 100)
                strategy.append(strategy_winrates[(wallet_id, addr)] * 100)
                wallet_ids.append(wallet_id[:12])

        if not general:
            continue

        fig = go.Figure()

        # Diagonal reference line: points on this line have identical general
        # and strategy win rates — no difference from the strategy filter
        fig.add_trace(go.Scatter(
            x=[0, 100],
            y=[0, 100],
            mode='lines',
            line=dict(color='grey', dash='dash'),
            name='Equal Win Rate',
            hoverinfo='skip'
        ))

        fig.add_trace(go.Scatter(
            x=general,
            y=strategy,
            mode='markers',
            marker=dict(color=colors[i % len(colors)], size=8),
            text=wallet_ids,
            hovertemplate=(
                'Wallet: %{text}<br>'
                'General Win Rate: %{x:.2f}%<br>'
                f'{strategy_name} Win Rate: ' + '%{y:.2f}%'
                '<extra></extra>'
            ),
            name=address
        ))

        fig.update_layout(
            title=dict(
                text=f'General Win Rate vs {strategy_name} Win Rate — {address}',
                font=dict(size=16, color='black')
            ),
            xaxis=dict(
                title='General Win Rate (%)',
                title_font=dict(color='black'),
                tickfont=dict(color='black'),
                gridcolor='lightgrey',
                range=[0, 100]
            ),
            yaxis=dict(
                title=f'{strategy_name} Win Rate (%)',
                title_font=dict(color='black'),
                tickfont=dict(color='black'),
                gridcolor='lightgrey',
                range=[0, 100]
            ),
            plot_bgcolor='white',
            paper_bgcolor='white',
            legend=dict(font=dict(color='black')),
            height=500
        )

        path = os.path.join(output_dir, f'winrate_vs_strategy_{address}.html')
        fig.write_html(path)
        print(f"Win rate vs strategy graph saved to '{path}'.")