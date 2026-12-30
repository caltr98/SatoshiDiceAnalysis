#pragma once

// Verify only the public examples cited in the chronology, using the existing immutable ledgers.
constexpr char cited[] = R"SQL(
SELECT checked(count(*)=12,'Cannot match source bytes for all complete snapshots')
FROM snapshots s SEMI JOIN read_blob('../../SatoshiDiceAnalysis/evidence/satoshidice/raw/gamerules/*.json') b
 ON sha256(b.content)=s.source_sha256;
CREATE VIEW linkgame AS SELECT payload.* FROM read_json_auto('announcements/cache/game-*.json',union_by_name=true);
CREATE VIEW played AS FROM '../bch-refresh-980113/ledger/finalize/fairness/bch-fairness-wager-events.parquet';
CREATE VIEW reconciled AS FROM '../bch-refresh-980113/ledger/finalize/outpoint-reconciliation.parquet';
CREATE VIEW archived AS FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/official_games.parquet';
CREATE VIEW linked_rows AS
 SELECT g.*,b.stake_sats,b.payout_sats,b.blockchain_win,b.bet_date,b.block_height,b.payout_txid
 FROM linkgame g LEFT JOIN played b ON b.bet_txid=g.depositTxHash AND b.bet_vout=g.vout;
SELECT checked(count(*)=15 AND count(DISTINCT id)=15 AND count(blockchain_win)=14
  AND bool_and(win=(roll<bet)) AND bool_and(coalesce(blockchain_win=win::INT,id=2509466))
  AND bool_and(coalesce(payout_sats=round((payout+refunded)*100000000)::BIGINT,id=2509466)),
  'Operator records and aggregate transfers') FROM linked_rows;
SELECT checked(count(*)=1 AND bool_and(g.vout=29 AND r.target_outputs=96 AND r.disposition='multiple_target_outputs'),
  'Multi-output example') FROM linkgame g JOIN reconciled r ON g.depositTxHash=r.bet_txid AND g.vout=r.bet_vout
 WHERE g.id=2509466;
SELECT checked(count(*)=2 AND bool_and(overmax AND betAmount=7.5) AND
  count(*) FILTER(id=946144 AND stake_sats=3448799768 AND NOT win AND payout=0 AND refunded=0)=1 AND
  count(*) FILTER(id=982652 AND stake_sats=2000000000 AND win AND payout=11.25 AND refunded=12.5
                  AND payoutTxHash=payout_txid)=1,'Above-maximum games') FROM linked_rows WHERE id IN (946144,982652);
SELECT checked(count(*)=2 AND
   count(*) FILTER(game_id=138258 AND bet_sats=50000 AND payout_sats=50687000 AND roll_threshold=64)=1 AND
   count(*) FILTER(game_id=2355 AND bet_sats=3000000000 AND payout_sats=3150000000 AND roll_threshold=61440)=1,
   'Historical game archive') FROM archived WHERE game_id IN (138258,2355);
)SQL";

constexpr char promotional_transfers[] = R"SQL(
CREATE VIEW prizes AS WITH extract AS (
 SELECT post_no,regexp_extract_all(body,'[a-fA-F0-9]{64}') AS hashes,
        regexp_extract_all(body,'\b[0-9]{7}\b') AS games,
        regexp_extract_all(body,'\b[qp][a-z0-9]{41}\b') AS addresses
 FROM posts WHERE topic='5551174' AND post_no::INT BETWEEN 2 AND 10
)
SELECT post_no,games[i]::BIGINT AS id,hashes[2*i-1] AS payment,hashes[2*i] AS prize,addresses[i] AS recipient
FROM extract,unnest(range(1,len(games)+1)) y(i);
CREATE VIEW chains AS FROM read_parquet([
 '../bch-refresh-980113/history/transactions_907677_908676.parquet',
 '../bch-refresh-980113/history/transactions_908677_909676.parquet',
 '../bch-refresh-980113/history/transactions_909677_910676.parquet',
 '../bch-refresh-980113/history/transactions_910677_911676.parquet',
 '../bch-refresh-980113/history/transactions_911677_912676.parquet',
 '../bch-refresh-980113/history/transactions_912677_913676.parquet']);
CREATE TEMP TABLE payments AS WITH tx AS (
 SELECT p.*,c.block_number,unnest(c.outputs) AS outp FROM chains c JOIN prizes p ON p.prize=c.hash
)
SELECT tx.id, tx.post_no,tx.prize,tx.block_number,tx.outp.value AS sats, g.depositTxHash=tx.payment AS correct_deposit,
   g.win,g.blockchain_win,g.payout_txid<>tx.prize AS diff_spend, g.payout_sats AS ordinary
FROM tx JOIN linked_rows g USING(id) WHERE list_contains(tx.outp.addresses,'bitcoincash:'||tx.recipient);
SELECT checked(count(*)=11 AND count(DISTINCT id)=11 AND count(DISTINCT prize)=11
    AND count(*) FILTER(NOT win AND ordinary=0)=4 AND count(*) FILTER(win AND ordinary>0)=7
    AND bool_and(coalesce(sats=2000000 AND correct_deposit AND diff_spend AND win=blockchain_win::BOOL,false)),
    'Promotional payments') FROM payments;
UPDATE events e SET evidence_and_limits=q.proof
FROM (
  SELECT post_no::INTEGER AS num,
    string_agg('Game '||id||' ('||if(win,'win','loss')||'), separate 0.02 BCH award at height '
       ||block_number||', tx '||prize||'.',' ' ORDER BY id) AS proof
  FROM payments GROUP BY post_no
) q WHERE e.topic='5551174' AND e.post_no=q.num;
)SQL";

inline void verify_games(Database& db) {
    db.run(cited);
    db.run(promotional_transfers);
    db.show("SELECT count(*) AS prizes,sum(win::INT) AS winning_rolls,sum(sats) AS award_sats FROM payments");
}
