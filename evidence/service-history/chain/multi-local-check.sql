SELECT checked(count(*)=135 AND min(first_height)=845677 AND max(last_height)=980113
 AND sum(blocks)=980113-845676 AND bool_and(last_height-first_height+1=blocks)
 AND countif(first_height<>before_height+1)=0,'late input continuity')
 FROM (SELECT *,lag(last_height) OVER(ORDER BY first_height) AS before_height FROM 'history/qa/bch-late-files.csv');
CREATE TEMP VIEW s AS FROM 'history/chain/bch-late-spends.parquet';
CREATE TEMP VIEW p AS FROM 'history/chain/bch-late-paid.parquet';
SELECT checked(count(*)=count(DISTINCT (bet_txid,bet_vout)) AND count(*)=count(DISTINCT(spend_hash,spend_vin))
 AND min(spend_height)>=845677 AND max(spend_height)<=980113 AND countif(spend_height<block_height)=0,
 'late input identity and height') FROM s JOIN target_tx USING(bet_txid);
SELECT checked(count(*)=count(DISTINCT spend_hash) AND count(*)=(SELECT count(DISTINCT spend_hash) FROM s)
 AND countif(len(paid)=0 OR paid IS NULL)=0,'late spender output coverage') FROM p;
SELECT checked(count(*)=0,'all spenders with outputs') FROM s ANTI JOIN p USING(spend_hash,spend_height);
COPY (
 SELECT count(*) AS referenced_including_change,count(DISTINCT spend_hash) AS spenders,
 countif(block_height<=845676) AS early_deposit_late_spend,countif(prev_sats IS NULL) AS missing_input_amount,
 count(DISTINCT bet_txid) AS referenced_deposits,min(spend_height) AS first_spend,max(spend_height) AS last_spend
 FROM s JOIN target_tx USING(bet_txid)
) TO 'history/qa/bch-late-audit.csv' (HEADER);
