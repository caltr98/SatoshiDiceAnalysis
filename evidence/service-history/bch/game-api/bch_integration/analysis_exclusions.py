"""Exact, user-approved BCH betting exclusions with shared-return bookkeeping.

This prepares views only. It does not replace a ledger, publish results, infer
unknown payment purposes, or change the separate money-transfer population.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

AUDIT_SHA256 = '7bf03414de222b96a2487b7a37315368bb91074949aa6fa93aaf5257ba480378'


def approved_events(audit_path: Path) -> tuple[list[dict], list[str]]:
    content = audit_path.read_bytes()
    if hashlib.sha256(content).hexdigest() != AUDIT_SHA256:
        raise ValueError('approved exclusion evidence changed')
    audit = json.loads(content)
    events = audit['exception_events']
    retained = [event['event_id'] for group in audit['settlement_reconciliation']['mismatch_evidence']
                for event in group['events']]
    if len(events) != 11 or len(set(retained)) != 30:
        raise ValueError('approved population does not match the saved decision')
    if {event['event_id'] for event in events} & set(retained):
        raise ValueError('exclusion conflicts with the explicitly retained returns')
    return events, retained


def prepare_exclusion_views(c, source: str, exceptions: list[dict]) -> dict:
    """Create approved_excluded_events and approved_retained_events views.

    A known excluded game's return can be credited on a sibling ledger row.
    Subtract it once from that wallet settlement, then use the existing stable
    event-ID ordering to credit the remaining return once. Preserve every
    untouched row and the separately observed payout transaction identity.
    """
    if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', source):
        raise ValueError('source must be a SQL relation identifier')
    if not exceptions or len({row['event_id'] for row in exceptions}) != len(exceptions):
        raise ValueError('empty or duplicate exclusion identities')
    c.execute('''CREATE TEMP TABLE approved_exclusion_keys(
        event_id VARCHAR, bet_txid VARCHAR, bet_vout INTEGER, stake_sats BIGINT,
        payout_txid VARCHAR, excluded_return_sats BIGINT)''')
    records = []
    for row in exceptions:
        amounts = [row['sent_to_dice_sats'], row['api_game_payout_sats'], row['confirmed_refund_sats']]
        if any(type(value) is not int or value < 0 for value in amounts):
            raise ValueError('exclusion amounts must be nonnegative integer satoshis')
        records.append((row['event_id'], row['bet_txid'], row['bet_vout'], amounts[0],
                        row['payout_txid'], amounts[1] + amounts[2]))
    c.executemany('INSERT INTO approved_exclusion_keys VALUES (?,?,?,?,?,?)', records)
    selected = c.execute(f'''SELECT count(*), count(DISTINCT e.event_id),
        count(*) FILTER(WHERE e.chain_id IS DISTINCT FROM 'BCH'
            OR e.bet_txid IS DISTINCT FROM x.bet_txid OR e.bet_vout IS DISTINCT FROM x.bet_vout
            OR e.stake_sats IS DISTINCT FROM x.stake_sats OR e.payout_txid IS DISTINCT FROM x.payout_txid
            OR e.wallet_id IS NULL OR e.payout_txid IS NULL)
        FROM {source} e JOIN approved_exclusion_keys x USING(event_id)''').fetchone()
    if selected != (len(exceptions), len(exceptions), 0):
        raise ValueError('missing, duplicate, or changed approved event/outpoint')
    c.execute(f'''CREATE TEMP VIEW approved_excluded_events AS
        SELECT e.* FROM {source} e JOIN approved_exclusion_keys x USING(event_id)''')
    c.execute(f'''CREATE TEMP TABLE approved_affected_settlements AS
        WITH removed AS (
            SELECT e.chain_id,e.wallet_id,e.payout_txid,count(*) excluded_events,
                   sum(x.excluded_return_sats)::BIGINT excluded_return_sats
            FROM {source} e JOIN approved_exclusion_keys x USING(event_id)
            GROUP BY e.chain_id,e.wallet_id,e.payout_txid)
        SELECT r.*,count(*) original_events, max(e.payout_sats)::BIGINT original_return_sats,
            (max(e.payout_sats)-r.excluded_return_sats)::BIGINT retained_return_sats,
            count(*)-r.excluded_events retained_events,
            count(DISTINCT e.payout_sats)=1
              AND min(e.same_actor_settlement_bets)=count(*)
              AND max(e.same_actor_settlement_bets)=count(*)
              AND sum(e.stake_sats+e.profit_sats)=max(e.payout_sats) original_closes
        FROM {source} e JOIN removed r USING(chain_id,wallet_id,payout_txid)
        GROUP BY r.chain_id,r.wallet_id,r.payout_txid,r.excluded_events,r.excluded_return_sats''')
    if c.execute('''SELECT count(*) FROM approved_affected_settlements
        WHERE original_closes IS NOT TRUE OR retained_return_sats<0
           OR (retained_events=0 AND retained_return_sats<>0)''').fetchone()[0]:
        raise ValueError('excluded shared settlement does not reconcile')
    c.execute(f'''CREATE TEMP VIEW approved_retained_events AS
        WITH retained AS (
          SELECT e.*,s.retained_return_sats,s.retained_events,
                 row_number() OVER(PARTITION BY e.chain_id,e.wallet_id,e.payout_txid ORDER BY e.event_id) credit_row
          FROM {source} e LEFT JOIN approved_affected_settlements s USING(chain_id,wallet_id,payout_txid)
          ANTI JOIN approved_exclusion_keys x USING(event_id)
        )
        SELECT * EXCLUDE(retained_return_sats,retained_events,credit_row) REPLACE(
            CASE WHEN retained_events IS NULL THEN payout_sats ELSE retained_return_sats END AS payout_sats,
            CASE WHEN retained_events IS NULL THEN payout_amount ELSE retained_return_sats/100000000.0 END AS payout_amount,
            CASE WHEN retained_events IS NULL THEN profit_sats
                 ELSE (CASE WHEN credit_row=1 THEN retained_return_sats ELSE 0 END)-stake_sats END::BIGINT AS profit_sats,
            CASE WHEN retained_events IS NULL THEN profit_amount
                 ELSE ((CASE WHEN credit_row=1 THEN retained_return_sats ELSE 0 END)-stake_sats)/100000000.0 END AS profit_amount,
            CASE WHEN retained_events IS NULL THEN same_actor_settlement_bets ELSE retained_events END::BIGINT AS same_actor_settlement_bets)
        FROM retained''')
    cursor = c.execute('SELECT * FROM approved_affected_settlements ORDER BY wallet_id,payout_txid')
    return dict(excluded_events=len(exceptions),
                excluded_stake_sats=sum(row[3] for row in records),
                excluded_return_sats=sum(row[5] for row in records),
                settlements=[dict(zip([col[0] for col in cursor.description], row)) for row in cursor.fetchall()])
