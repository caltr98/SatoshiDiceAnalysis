CREATE TEMP VIEW paid AS FROM 'history/chain/bch-early-paid.parquet';
SELECT checked(count(*)=count(DISTINCT spend_hash) AND count(*)=(SELECT count(*) FROM tx_list)
 AND countif(len(paid)=0 OR paid IS NULL)=0,'one output list per early spender') FROM paid;
SELECT checked(count(*)=0,'all referring inputs covered')
 FROM spent s ANTI JOIN paid p USING(spend_hash,spend_height);
SELECT checked(count(*)=1,'archived separate payout 2355')
 FROM 'history/qa/bch-amount-candidates.csv' WHERE game_id=2355 AND
 payment_txid='222257c067ed78ff2710df70d7138e6b124779004a73a9797668c3e755f576c2' AND payment_vout=0;
COPY (
 SELECT (SELECT count(*) FROM target_tx) AS target_transactions,(SELECT sum(targets) FROM target_tx) AS target_outputs,
  count(*) AS referenced_outputs_including_change,count(DISTINCT bet_txid) AS referenced_deposits,
  count(DISTINCT spend_hash) AS spenders,(SELECT sum(len(paid)) FROM paid) AS spend_outputs,
  min(spend_height) AS first_spend,max(spend_height) AS last_spend
 FROM spent
) TO 'history/qa/bch-server-audit.csv' (HEADER);
