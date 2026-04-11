import hashlib
import os
from collections import deque
from copy import deepcopy

import networkx as nx

from SatoshiDice.core import Strategy, PlayerDiceProfile, WheelResult


class WheelPatternFinder(Strategy):
    """
    Strategy implementation for detecting 'wheel' betting patterns.

    A wheel is a chain of transactions where a player repeatedly sends their
    change output straight back into a new SatoshiDice bet, creating a linked
    sequence of bets across multiple dice addresses. This class performs a BFS
    traversal of the transaction graph starting from each of the wallet's
    transactions, identifies chains that contain dice bets, records the bet
    outcomes, and exports an interactive graph for each discovered wheel.
    """

    def get_color_from_wallet(self, wallet_id):
        """
        Derives a deterministic hex color from a wallet ID using MD5.
        Used to visually distinguish change outputs belonging to different
        wallets in the transaction graph.
        """
        hash_object = hashlib.md5(wallet_id.encode())
        hex_hash = hash_object.hexdigest()
        return f"#{hex_hash[:6]}"

    def get_interesting_wallets(self, cur, limit, **kwargs):
        """
        Returns the top wallet IDs by total bet count, capped at limit.
        Unlike other strategies, wheel detection is not filtered by address
        because a wheel can span multiple dice addresses in one chain.
        Instead we rank directly from the filteredDice-enriched DB.
        """
        offset = kwargs.get('offset', 0)
        return self._get_ranked_wallets(cur, limit, offset=offset)

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Core detection logic. For each transaction sent by the wallet, performs
        a BFS over the transaction graph to find chains where change outputs are
        immediately recycled into new dice bets.

        Each TX is only processed once across all wheels via global_visited, so
        overlapping chains are not double-counted. A temporary profile is used
        to accumulate bet stats for the current wheel before committing them.

        A TX is considered valid for traversal only if it has exactly 1 input
        and 2 outputs (Wheel Pattern).
        """
        satoshi_helper = kwargs.get('satoshi_helper')
        max_visit      = kwargs.get('max_visit', 100)

        # Fetch all TXs sent by this wallet, oldest first, as BFS starting points
        query = """
            SELECT txid
            FROM satoshi_tx_received
            WHERE received_from = ?
            ORDER BY date ASC
        """
        cur.execute(query, (wallet_profile.wallet_id,))
        all_wallet_txs = [row[0] for row in cur.fetchall()]

        print(f'Found {len(all_wallet_txs)} candidate transactions.')

        # Tracks TXs already incorporated into a saved wheel to avoid reprocessing
        global_visited = set()

        for initial_tx in all_wallet_txs:

            if initial_tx in global_visited:
                print(f'X {initial_tx} already part of a previous wheel.')
                continue

            # Temporary profile to accumulate bet stats for this wheel only
            temp_profile = PlayerDiceProfile(wallet_profile.wallet_id)

            print(f'\nTrying initial TX: {initial_tx}')

            # Directed multigraph: nodes are TXs and dice-address hubs, edges are outputs
            G = nx.MultiDiGraph()
            queue   = deque([initial_tx])
            visited = {initial_tx}
            G.add_node(initial_tx, label='Root', color='black')

            # current_group increments each time the bet address changes,
            # giving each dice-address a unique node ID in the graph, even if multiple
            # of the same are found within the same wheel
            current_group    = 0
            num_visit        = 0
            last_bet_address = None
            found_wheel      = False
            bets_found       = 0

            while queue:

                if num_visit == max_visit:
                    print("Max visits reached.")
                    break

                num_visit  += 1
                current_tx  = queue.popleft()
                visited.add(current_tx)

                print(f'\n--- Processing TX: {current_tx}')

                # Ensure the TX and its outputs are parsed and stored in the DB
                satoshi_helper.process_tx(current_tx)

                # Retrieve all outputs for this TX
                find_outputs_q = """
                    SELECT address, wallet_id, amount, next_tx, og_txid
                    FROM outputs
                    WHERE og_txid = ?
                """
                cur.execute(find_outputs_q, (current_tx,))
                current_tx_outputs = cur.fetchall()

                if not current_tx_outputs:
                    print("No outputs found in DB. Stopping this branch.")
                    continue

                # Only process TXs with exactly 1 input and 2 outputs —
                # the canonical structure of a SatoshiDice bet (bet + change)
                cur.execute("SELECT COUNT(*) FROM inputs WHERE og_txid = ?", (current_tx,))
                input_count = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM outputs WHERE og_txid = ?", (current_tx,))
                output_count = cur.fetchone()[0]

                if not (input_count == 1 and output_count == 2):
                    print(f"  [SKIP] TX {current_tx} has {input_count} inputs and {output_count} outputs — skipping.")
                    continue

                # Fetch the timestamp used for secret-key resolution
                cur.execute("SELECT date FROM satoshi_tx_received WHERE txid = ?", (current_tx,))
                tx_date = cur.fetchone()[0]

                # A wheel node exists if at least one output goes to a dice address
                bet_is_present = any(address[0].startswith('1dice') for address in current_tx_outputs)

                if bet_is_present:

                    found_wheel = True
                    bets_found += 1

                    for out_address, out_wallet_id, sent_amount, out_next_tx, og_txid in current_tx_outputs:

                        if not out_next_tx:
                            continue

                        if out_address.startswith('1dice'):
                            # --- Dice bet output ---

                            # When the bet address changes, start a new group so
                            # the same address used in different stints gets distinct graph nodes
                            if last_bet_address and out_address != last_bet_address:
                                current_group += 1

                            last_bet_address = out_address

                            cur.execute(
                                "SELECT less_than, mult, chance FROM dice_chances WHERE address = ?",
                                (out_address,)
                            )
                            row           = cur.fetchone()
                            less_than_val = row[0]
                            mult          = row[1]
                            chance        = row[2]

                            secret_num    = secret_key_helper.find_lucky_number_with_retry(tx_date, current_tx,
                                                                                           out_address)

                            # Unique node ID combines address and group so the same
                            # dice address can appear multiple times in one wheel graph
                            unique_hub_id = f"{out_address}_{current_group}"

                            if not G.has_node(unique_hub_id):
                                G.add_node(unique_hub_id,
                                           label=f'Address : {out_address}\n< {less_than_val}',
                                           title=f"Chance to win : {chance * 100}%",
                                           color='black', shape='star')

                            if secret_num != -1:
                                # Outcome is known — record the bet and color the edge accordingly
                                has_won = secret_key_helper.find_winner(secret_num, less_than_val)
                                temp_profile.record_bet(
                                    cur,
                                    out_address,
                                    has_won,
                                    sent_amount,
                                    output_data["block_height"],
                                    output_data["block_pos"],
                                )

                                if has_won:
                                    G.add_edge(current_tx, unique_hub_id,
                                               title=f"Bet Won\nBet Amount : {sent_amount}\nPayout : {sent_amount * mult}\nSecret Hash : {secret_num}\nDate : {tx_date}",
                                               color='green', dashes=True)
                                else:
                                    G.add_edge(current_tx, unique_hub_id,
                                               title=f"Bet Lost\nBet Amount : {sent_amount}\nSecret Hash : {secret_num}\nDate : {tx_date}",
                                               color='red', dashes=True)
                            else:
                                # Secret key could not be resolved — mark outcome as unknown
                                G.add_edge(current_tx, unique_hub_id,
                                           title=f"Bet Outcome Not Known\nDate : {tx_date}",
                                           color='gray', dashes=True)

                        else:
                            # --- Change output — this is the chain link to the next bet TX ---

                            if not G.has_node(out_next_tx):
                                # Note any foreign wallet IDs seen in change outputs
                                if out_wallet_id != wallet_profile.wallet_id:
                                    wallet_profile.other_possible_wallets.append(out_wallet_id)

                                wallet_color = self.get_color_from_wallet(out_wallet_id)
                                G.add_node(out_next_tx,
                                           label=f'{out_address[:3]}...',
                                           title=f'Address : {out_address}\nBelongs to : {out_wallet_id}',
                                           color=wallet_color)

                            G.add_edge(current_tx, out_next_tx,
                                       title=f'Change Tx\nDate : {tx_date}', label='Change')

                            # Enqueue the next TX to continue the BFS traversal
                            if out_next_tx not in visited:
                                visited.add(out_next_tx)
                                queue.append(out_next_tx)
                                print(f"Added next TX to queue: {out_next_tx}")

                        print("Added Bet Node to Graph")

                else:
                    print("Chain stopped: No change output found.")

            if found_wheel:
                # Mark all TXs in this wheel as seen so they aren't reused
                global_visited.update(visited)
                wallet_profile.wheels.append(WheelResult(
                    initial_tx=initial_tx,
                    wheel_graph=G,
                    wheel_bet_stats=deepcopy(temp_profile.visit_stats)
                ))
                print(f'[SAVED] Wheel from TX {initial_tx} with {bets_found} bets.')
            else:
                print(f'No wheel found for TX: {initial_tx}. Trying next...')

        return wallet_profile

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        """
        Exports each discovered wheel as an interactive HTML graph file,
        numbered sequentially (wheel_00.html, wheel_01.html, …).
        """
        from PlotFunctions import plot_wheel_graph

        bfs_tree_dir = os.path.join(base_save_path, 'WalletID Analysis', 'wheel', wallet_profile.wallet_id)
        os.makedirs(bfs_tree_dir, exist_ok=True)

        for i, wheel in enumerate(wallet_profile.wheels):
            output_file = os.path.join(bfs_tree_dir, f"wheel_{i:02d}.html")
            plot_wheel_graph(wheel.wheel_graph, output_file=output_file)
            print(f"Saved wheel {i} to {output_file}")

    def plot_binomial(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates a binomial distribution overlay plot for each dice address
        found in the wallet's visit stats across all discovered wheels.
        """
        from PlotFunctions import plot_binomial_bet_graph

        for dice_address, stats in wallet_profile.visit_stats.items():

            binomial_distribution_path = os.path.join(
                base_save_path, 'WalletID Analysis', 'wheel',
                wallet_profile.wallet_id, dice_address,
                f'{wallet_profile.wallet_id}_binomial.html'
            )

            os.makedirs(os.path.dirname(binomial_distribution_path), exist_ok=True)
            plot_binomial_bet_graph(stats.wheel_bet_stats, binomial_distribution_path)
