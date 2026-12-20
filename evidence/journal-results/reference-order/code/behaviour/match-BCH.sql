CREATE TEMP TABLE linked AS
 SELECT DISTINCT x.id FROM matched_transaction x
 JOIN '../ledger/BCH.parquet' w USING (bet_txid,bet_vout)
 WHERE x.vout=w.payment_vout;
