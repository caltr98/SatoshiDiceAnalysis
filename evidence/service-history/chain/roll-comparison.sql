-- These are descriptive checks of the two dates in the H6 construction.
-- The eligible reference stays unchanged. Never choose between dates from the payment amount.
CREATE TEMP TABLE verified AS
 SELECT a.date AS day,a.secret_key FROM read_csv('keys.csv',header=true,auto_detect=false,null_padding=true,
    nullstr='NULL',columns={'date':'DATE','secret_key':'VARCHAR','position_key':'VARCHAR'}) a
 JOIN 'history/protocol/commitments.csv' b ON a.date=b.day
 WHERE b.position_hash IS NULL AND sha256(a.secret_key)=b.commitment;
SELECT checked(count(*)=793 AND count(DISTINCT day)=793,'validated days') FROM verified;
CREATE MACRO day_roll(d,key_text,tx,idx) AS
 CASE WHEN d<DATE '2014-06-20' THEN roll_native(key_text,tx,if(d<DATE '2013-01-03',-1,idx)::BIGINT) END;
CREATE TEMP TABLE refs AS
 WITH flags AS (
 SELECT a.cohort,a.discovery,a.n_target>1 AS multi,a.bet_txid,a.bet_vout,a.chain_date::DATE AS utc_day,
        hour(a.chain_date) AS utc_hour,a.threshold,a.payment_win,a.independent_win,
        day_roll(utc_day,k.secret_key,a.bet_txid,a.bet_vout)<a.threshold AS current_win,
        day_roll(utc_day-1,p.secret_key,a.bet_txid,a.bet_vout)<a.threshold AS prior_win
 FROM u a LEFT JOIN verified k ON k.day=a.chain_date::DATE LEFT JOIN verified p ON p.day=a.chain_date::DATE-1
 WHERE a.direct AND a.payment_win IS NOT NULL AND a.chain_date<DATE '2014-06-20'
 )
 SELECT *,CASE WHEN utc_hour<>0 OR current_win=prior_win THEN current_win END AS frozen,
        CASE WHEN utc_day<DATE '2013-01-03' THEN 'txid' ELSE 'txid:vout' END AS protocol FROM flags;
SELECT checked(count(independent_win)=6184837 AND countif(independent_win<>payment_win)=15289
 AND countif(independent_win IS DISTINCT FROM frozen)=0
 AND countif(utc_hour=0 AND current_win<>prior_win AND independent_win IS NOT NULL)=0,
 'cross-platform independent flags') FROM refs;
COPY (
 SELECT discovery,cohort,protocol,utc_hour,count(*) AS binary,
  count(independent_win) AS determinate,countif(independent_win<>payment_win) AS conflicts,
  countif(current_win=prior_win) AS equal_flag,countif(current_win<>prior_win) AS distinguishable,
  countif(current_win=prior_win AND current_win<>payment_win) AS neither_fits,
  countif(current_win<>prior_win AND current_win=payment_win) AS current_only,
  countif(current_win<>prior_win AND prior_win=payment_win) AS previous_only,
  countif(current_win IS NULL OR prior_win IS NULL) AS missing_date
 FROM refs GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-day-sensitivity.csv' (HEADER);
COPY (
 SELECT utc_hour,count(*) AS payments,count(independent_win) AS determinate,
    countif(independent_win<>payment_win) AS conflicts,
    countif(independent_win<>payment_win AND prior_win=payment_win) AS prior_also_computed_and_matches,
    countif(independent_win<>payment_win AND prior_win<>payment_win) AS both_disagree,
    countif(independent_win<>payment_win AND prior_win IS NULL) AS prior_unavailable,
    countif(current_win<>prior_win) AS distinct_flags,
    countif(current_win<>prior_win AND payment_win=current_win) AS favors_block_day,
    countif(current_win<>prior_win AND payment_win=prior_win) AS favors_previous_day,
    countif(current_win<>prior_win AND independent_win IS NULL) AS withheld
 FROM refs GROUP BY utc_hour ORDER BY utc_hour
) TO 'history/qa/btc-day-hour.csv' (HEADER);
