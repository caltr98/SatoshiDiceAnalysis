-- The other reported reimbursement concerns a 10 BCH deposit. Restrict its search
-- to the existing export, and check the recorded amount and outcome conflicts there too.
CREATE TABLE cases AS
 SELECT b.bet_txid,b.bet_vout,b.sent_sats,b.block_height,b.address,a.cashaddr,b.game_id,
     b.game_status,b.ledger_win,b.operator_win,b.reported_bet_sats,b.regular_payout_sats,b.refund_sats,
     b.overmax,b.disposition,b.attributable_sats,b.settlement_txid,b.separate_txid,b.payout_txid_claim,
     b.batch_size
 FROM 'history/bch/bch-outpoints.parquet' b JOIN
   (SELECT DISTINCT address,cashaddr FROM 'history/bch/bch-epochs.csv') a USING(address)
 WHERE b.block_height BETWEEN 478559 AND 845676
  AND (sent_sats=1000000000 OR ledger_win<>operator_win OR overmax OR game_status='amount_conflict');
SELECT CASE WHEN count(*)=288 AND countif(sent_sats=1000000000)=276 AND count(DISTINCT(bet_txid,bet_vout))=288
 THEN true ELSE error('public case inventory changed') END FROM cases;
COPY (FROM cases ORDER BY block_height,bet_txid,bet_vout) TO 'history/chain/cash-keys.csv' (HEADER);
