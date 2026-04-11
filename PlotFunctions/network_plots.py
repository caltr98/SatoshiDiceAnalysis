"""
network_plots.py
----------------
Network graph visualizations using pyvis:
- plot_wheel_graph       — wallet relationship graph built from a NetworkX MultiDiGraph
- plot_martingale_graph  — Martingale streak node graph
- plot_alembert_graph    — D'Alembert streak node graph
- plot_flat_bet_graph    — Flat bet streak node graph
"""

import json
import networkx as nx
from pyvis.network import Network

from .palette import (
    EDGE_NEUTRAL_COLOR,
    LOSS_COLOR,
    NODE_DEFAULT_COLOR,
    NODE_HIGHLIGHT_COLOR,
    WIN_COLOR,
)


def plot_wheel_graph(G, output_file='wallet_graph.html'):
    """
    Renders a pre-built NetworkX MultiDiGraph as an interactive pyvis HTML file.

    Node and edge attributes (label, title, color, shape, dashes) are expected
    to have been set by WheelPatternFinder.analyze before this function is called.
    Layout positions are computed with Kamada-Kawai (falls back to spring layout
    if the graph is disconnected or the algorithm fails). Physics is disabled so
    nodes stay in their computed positions after rendering.

    Node size distinguishes dice-address hubs (star shape, size 22) from plain
    transaction nodes (dot shape, size 14). Edge colors carry outcome meaning:
    shared-palette win/loss/unknown values.

    Note: pyvis uses a left-handed coordinate system, so X and Y from NetworkX
    are swapped and Y is negated to produce a conventional top-down layout.
    """
    net = Network(
        height='100vh',
        width='100%',
        directed=True,
        bgcolor='#ffffff',
        font_color='#1a1a2e',
        notebook=False
    )

    net.set_options("""
    {
      "physics": {
        "enabled": false
      },
      "edges": {
        "smooth": { "type": "curvedCW", "roundness": 0.2 },
        "arrows": { "to": { "enabled": true, "scaleFactor": 0.6 } },
        "font": { "size": 22, "color": "#5B6C8F", "align": "middle" }
      },
      "nodes": {
        "font": { "size": 22, "color": "#1a1a2e" },
        "borderWidth": 2,
        "shadow": { "enabled": true, "color": "rgba(0,0,0,0.1)", "size": 6 }
      },
      "interaction": {
        "hover": true,
        "tooltipDelay": 100,
        "navigationButtons": true,
        "keyboard": true
      }
    }
    """)

    # Kamada-Kawai gives a better spread for sparse graphs; fall back to spring
    # layout if it raises (e.g. disconnected components or numerical issues)
    try:
        pos = nx.kamada_kawai_layout(G, scale=6000)
    except Exception:
        pos = nx.spring_layout(G, k=5, iterations=200, seed=42)

    for node_id, attrs in G.nodes(data=True):

        x, y = pos[node_id]

        net.add_node(
            str(node_id),
            label=attrs.get('label', str(node_id)[:10]),
            title=attrs.get('title', ''),
            color={
                'background': attrs.get('color', NODE_DEFAULT_COLOR),
                'border': '#1a1a2e',
                'highlight': {
                    'background': '#f3f4f6',
                    'border': NODE_HIGHLIGHT_COLOR
                }
            },
            shape=attrs.get('shape', 'dot'),
            # Dice-address hub nodes (star) are rendered larger for visual emphasis
            size=22 if attrs.get('shape') == 'star' else 14,
            font={'color': '#1a1a2e', 'size': 11},
            # Swap axes and negate Y: pyvis (0,0) is top-left, NetworkX is center
            x=float(y),
            y=-float(x),
            physics=False
        )

    for src, dst, attrs in G.edges(data=True):
        net.add_edge(
            str(src),
            str(dst),
            title=attrs.get('title', ''),
            label=attrs.get('label', ''),
            color=attrs.get('color', EDGE_NEUTRAL_COLOR),
            dashes=attrs.get('dashes', False),
            width=2
        )

    net.write_html(output_file)
    print(f'Graph saved to {output_file}')


def plot_martingale_graph(martingale_streaks, filename='martingale_graph.html'):
    """
    Renders detected Martingale streaks as a column-per-streak node graph.

    Each bet is a square node colored with the shared high-contrast win/loss
    palette. Nodes within
    the same streak are laid out vertically (increasing Y), and streaks are
    spaced horizontally so all streaks are visible side-by-side.

    Edge labels show the Martingale progression rule applied between two
    consecutive bets: 'x2' after a loss (doubling), 'base' after a win (reset).
    Physics is disabled via fixed node coordinates so the layout is stable.
    The select_menu and filter_menu options let the user filter by streak ID
    in the rendered HTML.
    """
    net = Network(
        height='1920px',
        width='100%',
        bgcolor='#ffffff',
        directed=True,
        cdn_resources='in_line',
        select_menu=True,    # enables a dropdown to highlight individual nodes
        filter_menu=True     # enables a filter panel for node/edge attributes
    )

    for streak_id, streak in enumerate(martingale_streaks):
        for i, (tx_date, received_amount, txid, current_win, *_) in enumerate(streak):

            short_id = f'{txid[:8]}...'
            color    = WIN_COLOR if current_win else LOSS_COLOR
            node_id  = f'{streak_id}_{txid}'  # namespaced to avoid collisions across streaks

            net.add_node(
                node_id,
                label=f'{short_id}\n{received_amount:.4f}',
                title=f'Streak {streak_id}\nTXID: {txid}\nDate: {tx_date}\nAmount: {received_amount}\nWin: {current_win}',
                color=color,
                streak=f'{streak_id}',   # custom attribute used by filter_menu
                shape='square',
                x=streak_id * 150,       # horizontal spacing between streaks
                y=i * 300                # vertical spacing between bets in a streak
            )

            if i > 0:
                # Connect this bet to the previous one in the same streak
                prev_tx_date, prev_amount, prev_txid, prev_win, *_ = streak[i - 1]
                prev_node_id = f'{streak_id}_{prev_txid}'
                # Edge label reflects the Martingale rule applied to reach this bet
                edge_label = 'x2' if not prev_win else 'base'

                net.add_edge(
                    prev_node_id,
                    node_id,
                    label=edge_label,
                    title=f'{prev_amount:.4f} → {received_amount:.4f}',
                    color=EDGE_NEUTRAL_COLOR
                )

    options = {
        'nodes': {
            'fixed': {'x': True, 'y': True},   # prevent physics from moving nodes
            'font': {'color': '#333333', 'size': 12}
        },
        'edges': {
            'color': {'color': EDGE_NEUTRAL_COLOR, 'highlight': '#333333'},
            'arrows': {'to': {'enabled': True, 'scaleFactor': 0.5}},
            'font': {'color': '#555555', 'size': 12, 'background': 'white'}
        },
        'configure': {'enabled': True, 'filter': ['layout', 'physics', 'nodes']}
    }

    net.set_options(json.dumps(options))

    html = net.generate_html()
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f'Graph saved to {filename}')


def plot_alembert_graph(alembert_streaks, filename='alembert_graph.html'):
    """
    Renders detected D'Alembert streaks as a column-per-streak node graph.

    Layout mirrors create_martingale_graph, using the same high-contrast
    win/loss palette,
    streaks spread horizontally, bets stacked vertically within each streak.

    Edge labels show the actual BTC change applied between consecutive bets,
    reflecting the D'Alembert rule: a positive delta (+x.xxxx) after a loss
    (bet increased by one unit) and a negative delta (-x.xxxx) after a win
    (bet decreased by one unit). Dot-shaped nodes are used instead of squares
    to visually distinguish this strategy from Martingale in combined reports.
    """
    net = Network(
        height='900px',
        width='100%',
        bgcolor='#ffffff',
        directed=True,
        cdn_resources='in_line'
    )

    for streak_id, streak in enumerate(alembert_streaks):
        for i, (tx_date, received_amount, txid, current_win, *_) in enumerate(streak):

            short_id = f'{txid[:8]}...'
            color    = WIN_COLOR if current_win else LOSS_COLOR
            node_id  = f'{streak_id}_{txid}'  # namespaced to avoid collisions across streaks

            net.add_node(
                node_id,
                label=f'{short_id}\n{received_amount:.4f}',
                title=f'Streak {streak_id}\nTXID: {txid}\nDate: {tx_date}\nAmount: {received_amount}\nWin: {current_win}',
                color=color,
                shape='dot',
                x=streak_id * 150,
                y=i * 300
            )

            if i > 0:
                # Connect this bet to the previous one in the same streak
                prev_tx_date, prev_amount, prev_txid, prev_win, *_ = streak[i - 1]
                prev_node_id = f'{streak_id}_{prev_txid}'

                # Edge label shows the BTC delta reflecting the D'Alembert rule:
                # increase by base unit after a loss, decrease after a win
                if not prev_win:
                    edge_label = f'+{received_amount - prev_amount:.4f}'
                else:
                    edge_label = f'-{prev_amount - received_amount:.4f}'

                net.add_edge(
                    prev_node_id,
                    node_id,
                    label=edge_label,
                    title=f'{prev_amount:.4f} → {received_amount:.4f}',
                    color=EDGE_NEUTRAL_COLOR
                )

    options = {
        'nodes': {
            'fixed': {'x': True, 'y': True}    # prevent physics from moving nodes
        },
        'edges': {
            'arrows': {'to': {'enabled': True, 'scaleFactor': 0.5}},
            'font': {'color': '#333333', 'size': 12, 'background': 'white'}
        },
        'configure': {'enabled': True, 'filter': ['layout', 'physics', 'nodes']}
    }

    net.set_options(json.dumps(options))

    html = net.generate_html()
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f'Graph saved to {filename}')


def plot_flat_bet_graph(flat_bet_streaks, filename='flat_bet_graph.html'):
    """
    Renders detected flat-bet streaks as a column-per-streak node graph.

    Layout and color scheme are identical to the other streak graphs
    (high-contrast win/loss nodes, columns per streak, vertical bet order).
    Because flat
    betting uses a constant amount, edges carry no label — only a hover tooltip
    showing the two amounts — so the graph focuses purely on the win/loss
    sequence rather than bet-size progression.
    """
    net = Network(
        height='900px',
        width='100%',
        bgcolor='#ffffff',
        directed=True,
        cdn_resources='in_line',
        select_menu=True,    # enables a dropdown to highlight individual nodes
        filter_menu=True     # enables a filter panel for node/edge attributes
    )

    for streak_id, streak in enumerate(flat_bet_streaks):
        for i, (tx_date, received_amount, txid, current_win, *_) in enumerate(streak):

            short_id = f'{txid[:8]}...'
            color    = WIN_COLOR if current_win else LOSS_COLOR
            node_id  = f'{streak_id}_{txid}'  # namespaced to avoid collisions across streaks

            net.add_node(
                node_id,
                label=f'{short_id}\n{received_amount:.4f}',
                title=f'Streak {streak_id}\nTXID: {txid}\nDate: {tx_date}\nAmount: {received_amount}\nWin: {current_win}',
                color=color,
                streak=f'{streak_id}',   # custom attribute used by filter_menu
                x=streak_id * 150,
                y=i * 300
            )

            if i > 0:
                # Connect this bet to the previous one in the same streak
                prev_tx_date, prev_amount, prev_txid, prev_win, *_ = streak[i - 1]
                prev_node_id = f'{streak_id}_{prev_txid}'

                # No edge label: amounts are constant, so the progression is implicit
                net.add_edge(
                    prev_node_id,
                    node_id,
                    title=f'{prev_amount:.4f} → {received_amount:.4f}',
                    color=EDGE_NEUTRAL_COLOR
                )

    options = {
        'nodes': {
            'fixed': {'x': True, 'y': True}    # prevent physics from moving nodes
        },
        'edges': {
            'arrows': {'to': {'enabled': True, 'scaleFactor': 0.5}},
            'font': {'color': '#333333', 'size': 12, 'background': 'white'}
        },
        'configure': {'enabled': True, 'filter': ['layout', 'physics', 'nodes']}
    }

    net.set_options(json.dumps(options))

    html = net.generate_html()
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f'Graph saved to {filename}')
