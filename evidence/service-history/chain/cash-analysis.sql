CREATE VIEW transfers AS FROM 'history/chain/cash-transfers.parquet';
SELECT checked(count(*)=count(DISTINCT hash),'repeated transaction in BCH export') FROM transfers;
CREATE TABLE payments AS
 SELECT hash,block_number,block_timestamp,p.vout,p.recipients,p.sats
 FROM transfers t,unnest(t.paid) p(p);
CREATE TABLE sources AS
 SELECT hash,i.vin,i.prev,i.vout,i.owners
 FROM transfers t,unnest(t.sources) s(i);
CREATE TABLE deposits AS
 SELECT c.*,p.block_timestamp AS placed_at,s.owners[1] AS sender,p.sats AS recorded_sent,p.recipients
 FROM cases c JOIN payments p ON p.hash=c.bet_txid AND p.vout=c.bet_vout AND p.block_number=c.block_height
 LEFT JOIN sources s ON s.hash=c.bet_txid AND s.vin=0;
SELECT checked(count(*)=288 AND countif(sent_sats<>recorded_sent OR NOT list_contains(recipients,cashaddr))=0,
   'deposit export amount, height, output or address') FROM deposits;

-- A match to the same address only lists candidates, without assigning an absent game ID.
COPY (
 SELECT n.reported_game,n.announced_hash,n.reported_sent,n.reported_played,p.block_number,
        p.block_timestamp AS paid_at,p.vout,p.recipients[1] AS recipient,p.sats,
        d.bet_txid,d.bet_vout,d.block_height,d.placed_at,d.sender,d.game_id AS observed_game_id,
        d.ledger_win,d.reported_bet_sats,d.regular_payout_sats,d.refund_sats,d.attributable_sats,
        n.reported_sent-n.reported_played-p.sats AS difference_sats,
        'https://www.reddit.com/r/btc/comments/gw4ryd/' AS public_record
 FROM notices n LEFT JOIN payments p ON p.hash=n.announced_hash
 LEFT JOIN deposits d ON d.sent_sats=n.reported_sent AND list_contains(p.recipients,d.sender)
       AND d.block_height<=p.block_number
 ORDER BY n.reported_game,p.vout,d.block_height,d.bet_txid,d.bet_vout
) TO 'history/qa/bch-june-checks.csv' (HEADER);

COPY (
 SELECT d.bet_txid,d.bet_vout,d.block_height,d.placed_at,d.sent_sats,d.game_id,d.sender,d.ledger_win,
        d.operator_win,d.reported_bet_sats,d.regular_payout_sats,d.refund_sats,d.attributable_sats,
        d.batch_size,d.settlement_txid,d.payout_txid_claim,d.separate_txid,
        p.hash AS transfer_id,p.block_number AS payment_height,p.vout,p.recipients,p.sats,
        list_contains(p.recipients,d.sender) AS pays_first_input,
        EXISTS(SELECT 1 FROM sources s WHERE s.hash=p.hash AND s.prev=d.bet_txid AND s.vout=d.bet_vout)
          AS spends_deposit
 FROM deposits d LEFT JOIN payments p ON p.hash IN (d.settlement_txid,d.payout_txid_claim,d.separate_txid)
 WHERE d.game_id IS NOT NULL OR d.sent_sats=1000000000
 ORDER BY d.block_height,d.bet_txid,d.bet_vout,p.hash,p.vout
) TO 'history/qa/bch-case-transfers.csv' (HEADER);
COPY (SELECT r.hash,t.block_number,t.filename FROM requested r LEFT JOIN transfers t USING(hash) ORDER BY r.hash)
 TO 'history/qa/bch-case-coverage.csv' (HEADER);
SELECT checked(count(*)=1 AND max(difference_sats)=799768,'reproduced 946144')
 FROM 'history/qa/bch-june-checks.csv' WHERE reported_game=946144 AND observed_game_id=946144;
