"""
streak_plots.py
---------------
Visualization functions for streak-based analysis:
- plot_streak_length_histogram        — streak length distribution per address
- plot_streaks_outcome_summary        — ended win/loss and net profit/loss
- plot_global_avg_streak_profit_loss  — global average profit vs loss with std dev error bars
- plot_streak_gain_boxplot            — box plot of per-streak BTC gain/loss distributions
"""

import os
from collections import Counter, defaultdict
import plotly.graph_objects as go
import statistics
import seaborn as sns
import matplotlib.pyplot as plt
import matplotlib.backends.backend_pdf as pdf_backend
import numpy as np

def plot_streak_length_histogram(wallet_profiles, strategy_name, output_dir):
    """
    One bar chart per dice address showing how many streaks existed at each length.

    Short streaks vastly outnumber long ones so the Y axis is log-scaled.
    Lengths are bucketed (e.g. 11-15, 16-20) rather than plotted individually
    so the chart stays readable even when max streak length is in the hundreds.
    Only stats objects with a streak_history attribute are included, so this is
    safe to call with visit_stats as well as streak_stats.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Group raw streak lengths by dice address across all wallets
    buckets = defaultdict(list)

    for wallet_id, profile in wallet_profiles.items():
        for dice_address, stats in profile._active_stats.items():
            if not hasattr(stats, 'streak_history'):
                continue
            for streak in stats.streak_history:
                buckets[dice_address].append(len(streak))

    for dice_address, lengths in buckets.items():

        short_address = f"{dice_address[:8]}..."

        if not lengths:
            continue

        total_streaks = len(lengths)
        avg_length = sum(lengths) / total_streaks
        max_length = max(lengths)

        ranges = [
            (6, 6, '6'),
            (7, 7, '7'),
            (8, 8, '8'),
            (9, 9, '9'),
            (10, 10, '10'),
            (11, 15, '11-15'),
            (16, 20, '16-20'),
            (21, 30, '21-30'),
            (31, 50, '31-50'),
            (51, 100, '51-100'),
            (101, 150, '101-150'),
            (151, 200, '151-200'),
            (201, float('inf'), '>200')
        ]

        # Pre-fill every bucket with 0 so the X axis is always the same across addresses
        binned_counts = {r[2]: 0 for r in ranges}

        for l in lengths:
            for min_val, max_val, label in ranges:
                if min_val <= l <= max_val:
                    binned_counts[label] += 1
                    break

        x_labels = list(binned_counts.keys())
        y_values = list(binned_counts.values())

        # Leave the label blank for empty buckets so the chart isn't cluttered with zeros
        bar_text = [f"<b>{val}</b>" if val > 0 else "" for val in y_values]

        fig = go.Figure(go.Bar(
            x=x_labels,
            y=y_values,
            text=bar_text,
            textposition='outside',
            textfont=dict(size=20, color='black'),
            marker_color='steelblue',
            hovertemplate='<b>Streak Length: %{x}</b><br><b>Count:</b> %{y}<extra></extra>'
        ))

        fig.update_layout(
            font=dict(size=18, color='black'),
            title=dict(
                text=f'<b>{strategy_name} — Streak Length Distribution</b><br><b>{short_address}</b>',
                font=dict(size=26, color='black')
            ),
            xaxis=dict(
                title='<b>Streak Length (number of bets)</b>',
                title_font=dict(size=28, color='black'),
                tickfont=dict(size=24, color='black'),
                tickangle=0
                # dtick=1 intentionally omitted — Plotly glitches on categorical strings with dtick
            ),
            yaxis=dict(
                title='<b>Number of Streaks</b>',
                title_font=dict(size=28, color='black'),
                tickfont=dict(size=24, color='black'),
                type='log',
                gridcolor='lightgrey',
                dtick=1
            ),
            margin=dict(t=250, r=50),
            plot_bgcolor='white',
            paper_bgcolor='white',
            bargap=0.1,
            showlegend=False,
            height=600
        )

        fig.add_annotation(
            text=(
                f"<b>Total Streaks:</b> {total_streaks}<br>"
                f"<b>Avg Streak Length:</b> {avg_length:.2f}<br>"
                f"<b>Max Streak Length:</b> {max_length}"
            ),
            xref='paper', yref='paper',
            x=1.0, y=1.15,
            xanchor='right',
            yanchor='bottom',
            showarrow=False,
            align='right',
            font=dict(size=30, color='black'),
            bgcolor='white',
            bordercolor='black',
            borderwidth=2
        )

        base_name = f'{strategy_name}_{dice_address}_streak_length_histogram'
        html_path = os.path.join(output_dir, f'{base_name}.html')
        pdf_path = os.path.join(output_dir, f'{base_name}.pdf')

        fig.write_html(html_path)
        fig.write_image(pdf_path, width=1920, height=1080)
        print(f"Histogram saved as HTML and PDF to '{output_dir}'.")


def plot_streaks_outcome_summary(wallet_profiles, strategy_name, output_dir):
    """
    Stacked bar chart with four groups on the X axis, one bar per dice address:

      - Ended Win  / Ended Loss  : whether the streak's final bet was a win or loss
      - Net Profit / Net Loss    : whether the streak's total BTC balance was positive

    The two pairs are shown together because a streak can end on a win yet still
    be net negative if earlier losses were large enough — and vice versa.
    """
    os.makedirs(output_dir, exist_ok=True)

    address_ended_win = defaultdict(int)
    address_ended_loss = defaultdict(int)
    address_profit = defaultdict(int)
    address_loss = defaultdict(int)

    for wallet_id, profile in wallet_profiles.items():
        for address, stats in profile.streak_stats.items():
            address_ended_win[address] += stats.streaks_ended_with_win
            address_ended_loss[address] += stats.streaks_ended_with_loss
            address_profit[address] += stats.streaks_with_profit
            address_loss[address] += stats.streaks_with_loss

    sorted_addresses = sorted(address_profit.keys())
    colors = ['steelblue', 'orangered', 'green', 'purple', 'gold']

    fig = go.Figure()

    bold_categories = ['<b>Ended Win</b>', '<b>Ended Loss</b>', '<b>Net Profit</b>', '<b>Net Loss</b>']

    for i, address in enumerate(sorted_addresses):

        short_address = f"{address[:8]}..."

        fig.add_trace(go.Bar(
            x=bold_categories,
            y=[
                address_ended_win[address],
                address_ended_loss[address],
                address_profit[address],
                address_loss[address]
            ],
            name=f'<b>{short_address}</b>',
            marker_color=colors[i % len(colors)],
            opacity=1.0,
            hovertemplate='%{x}<br>Count: %{y}<extra>' + address + '</extra>'
        ))

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>Streak Outcome Summary — {strategy_name}</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title='<b>Outcome</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
        ),
        yaxis=dict(
            title='<b>Number of Streaks</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey'
        ),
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

    html_path = os.path.join(output_dir, 'streaks_outcome_summary.html')
    pdf_path = os.path.join(output_dir, 'streaks_outcome_summary.pdf')

    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Streak outcome summary saved as HTML and PDF to '{output_dir}'.")

def plot_global_avg_streak_profit_loss(wallet_profiles, strategy_name, output_dir):
    """
    Two-bar chart: global average profit for winning streaks (green) and global
    average loss for losing streaks (red), with one-sided std dev error bars.

    Error bars extend upward on the profit bar and downward on the loss bar.
    Sigma annotations are placed next to each bar so exact volatility is readable
    without hovering.
    """
    global_profits = []
    global_losses = []

    for profile in wallet_profiles.values():
        for stats in profile._active_stats.values():
            if not hasattr(stats, 'streak_history'):
                continue

            for streak in stats.streak_history:
                profit = stats.calculate_streak_profit(streak)
                if profit > 0:
                    global_profits.append(profit)
                elif profit < 0:
                    global_losses.append(abs(profit))

    avg_profit = statistics.mean(global_profits) if global_profits else 0.0
    avg_loss = statistics.mean(global_losses) if global_losses else 0.0

    std_profit = statistics.stdev(global_profits) if len(global_profits) >= 2 else 0.0
    std_loss = statistics.stdev(global_losses) if len(global_losses) >= 2 else 0.0

    fig = go.Figure(data=[
        go.Bar(
            name='<b>Global Avg Profit</b>',
            x=['<b>Winning Streaks</b>'],
            y=[avg_profit],
            marker_color='#1a7a4a',
            text=[f'<b>+{avg_profit:.6f} BTC</b>'],
            textfont=dict(size=20, color='white'),
            textposition='auto',
            error_y=dict(
                type='data',
                array=[std_profit],
                arrayminus=[0],
                symmetric=False,
                visible=True,
                color='black',
                thickness=2.5
            )
        ),
        go.Bar(
            name='<b>Global Avg Loss</b>',
            x=['<b>Losing Streaks</b>'],
            y=[-avg_loss],
            marker_color='#a61c0e',
            text=[f'<b>-{avg_loss:.6f} BTC</b>'],
            textfont=dict(size=20, color='white'),
            textposition='auto',
            error_y=dict(
                type='data',
                array=[0],
                arrayminus=[std_loss],
                symmetric=False,
                visible=True,
                color='black',
                thickness=2.5
            )
        )
    ])

    fig.update_layout(
        font=dict(size=18, color='black'),
        title=dict(
            text=f'<b>{strategy_name}: Global Average Streak yielding Profit vs. Loss</b>',
            font=dict(size=28, color='black')
        ),
        xaxis=dict(
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            # dtick=1 intentionally omitted here
        ),
        yaxis=dict(
            title='<b>Amount (BTC)</b>',
            title_font=dict(size=28, color='black'),
            tickfont=dict(size=24, color='black'),
            gridcolor='lightgrey'
        ),
        plot_bgcolor='white',
        paper_bgcolor='white',
        showlegend=False,
        hovermode='x',
        height=600,
        annotations=[
            dict(
                x='<b>Winning Streaks</b>',
                y=avg_profit,
                text=f'<b>σ = {std_profit:.6f} BTC</b>',
                showarrow=False,
                yanchor='bottom',
                yshift=30,
                font=dict(size=20, color='#145c37')
            ),
            dict(
                x='<b>Losing Streaks</b>',
                y=-avg_loss,
                text=f'<b>σ = {std_loss:.6f} BTC</b>',
                showarrow=False,
                yanchor='top',
                yshift=-30,
                font=dict(size=20, color='#7a1509')
            ),
            dict(
                x=0.5, y=1.05,
                xref='paper', yref='paper',
                showarrow=False,
                text='<b>Error bars represent Standard Deviation (Volatility)</b>',
                font=dict(size=18, color='gray')
            )
        ]
    )

    os.makedirs(output_dir, exist_ok=True)

    base_name = f'{strategy_name}_global_avg_profit_loss'
    html_path = os.path.join(output_dir, f'{base_name}.html')
    pdf_path = os.path.join(output_dir, f'{base_name}.pdf')

    fig.write_html(html_path)
    fig.write_image(pdf_path, width=1920, height=1080)
    print(f"Saved global average profit/loss chart as HTML and PDF to '{output_dir}'.")

def plot_streak_gain_boxplot(wallet_profiles, strategy_name, output_dir):
    """
    Side-by-side box plots of per-streak BTC gain (left) and loss (right).

    symlog scale on both axes so the extreme outliers don't compress the bulk
    of the distribution. Sigma is shown in the title of each subplot.
    Saved as a single-page PDF via matplotlib's PdfPages.
    """
    sns.set_style("whitegrid")

    profit_gains = []
    loss_gains = []

    for profile in wallet_profiles.values():
        for stats in profile.streak_stats.values():
            for streak in stats.streak_history:
                p = stats.calculate_streak_profit(streak)
                if p > 0:
                    profit_gains.append(p)
                elif p < 0:
                    loss_gains.append(p)

    profit_std = np.std(profit_gains, ddof=1) if len(profit_gains) > 1 else 0
    loss_std = np.std(loss_gains, ddof=1) if len(loss_gains) > 1 else 0

    fig, (ax_profit, ax_loss) = plt.subplots(1, 2, figsize=(16, 8), facecolor='white')

    ax_profit.set_facecolor('white')
    ax_loss.set_facecolor('white')

    sns.boxplot(y=profit_gains, ax=ax_profit, color="#2ecc71")
    ax_profit.set_yscale('symlog', linthresh=0.01)
    ax_loss.set_yscale('symlog', linthresh=0.01)
    ax_profit.set_title(f"Profitable Streaks (n={len(profit_gains):,})\nσ = {profit_std:.8f} BTC", fontsize=13)
    ax_profit.set_ylabel("Net BTC Gain per Streak", fontsize=12)

    sns.boxplot(y=loss_gains, ax=ax_loss, color="#e74c3c")
    ax_loss.set_title(f"Losing Streaks (n={len(loss_gains):,})\nσ = {loss_std:.8f} BTC", fontsize=13)
    ax_loss.set_ylabel("Net BTC Loss per Streak", fontsize=12)

    plt.suptitle(f"{strategy_name} — Streak Gain Distribution", fontsize=18, fontweight='bold')
    plt.tight_layout()

    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, f"{strategy_name}_streak_gain_boxplot.pdf")

    with pdf_backend.PdfPages(out_path) as pdf:
        pdf.savefig(fig, facecolor=fig.get_facecolor(), edgecolor='none')

    plt.close(fig)
    print(f"Saved → {out_path}")