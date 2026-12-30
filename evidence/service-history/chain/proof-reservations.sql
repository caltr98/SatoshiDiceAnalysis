-- An additional game cannot claim an output already assigned in the independent tail records.
-- Earlier single-target records often name only the transaction. Preserve those overlaps separately.
CREATE TEMP VIEW data AS FROM 'history/bch/linked-outpoints.parquet';
CREATE TEMP TABLE candidates AS
 SELECT spend_hash AS h FROM 'history/chain/bch-early-paid.parquet'
 UNION SELECT spend_hash FROM 'history/chain/bch-late-paid.parquet'
 UNION SELECT payout_txid_claim FROM 'history/chain/bch-claims.parquet' WHERE payout_txid_claim IS NOT NULL;
CREATE TEMP VIEW raw_references AS
 SELECT bet_txid,bet_vout,unnest([settlement_txid,separate_txid,payout_txid_claim,
           prize_txid,reimbursement_txid]) AS h
 FROM data WHERE target_outputs=1
 UNION ALL SELECT bet_txid,bet_vout,announced_hash FROM 'history/qa/bch-repayment-links.csv';
-- Keep both publicly identified prize transactions out of ordinary settlement evidence.
COPY (
 SELECT DISTINCT p.game_id,p.prize_txid,c.h IS NOT NULL AS shares_candidate
 FROM 'history/chain/public-transfers.csv' p LEFT JOIN candidates c ON p.prize_txid=c.h ORDER BY p.game_id
) TO 'history/qa/bch-prize-overlap.csv' (HEADER);
SELECT checked(count(*)=2 AND countif(shares_candidate)=0,'inspect prize hashes before attributing any overlap')
 FROM 'history/qa/bch-prize-overlap.csv';
COPY (
 SELECT h,count(DISTINCT(bet_txid,bet_vout)) AS single_keys
 FROM raw_references SEMI JOIN candidates USING(h) GROUP BY h
) TO 'history/chain/bch-single-overlap.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
COPY (
 SELECT bet_txid,bet_vout,physical_payout_txid AS h,payout_vout AS vout,matched_amount_sats AS known_paid
 FROM '../bch-refresh-980113/rules/game-api/game-payout-outpoints.parquet'
 WHERE physical_payout_txid IS NOT NULL
) TO 'history/chain/bch-tail-reserved.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
SELECT checked(count(*)=count(DISTINCT(h,vout)) AND count(*)=count(known_paid)
 AND countif(known_paid<=0)=0,'reserved payouts are unique and positive')
 FROM 'history/chain/bch-tail-reserved.parquet';
