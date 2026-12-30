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

-- H4/H6. Apply the same rule to the two observed block timestamps, never select a date by fit.
CREATE TEMP VIEW previous AS SELECT bet_txid, bet_vout, old_win::BOOLEAN AS earlier_win
 FROM 'btc-evidence-complete.parquet' WHERE old_win IS NOT NULL
 UNION ALL SELECT bet_txid,bet_vout,old_win::BOOLEAN FROM 'history/chain/other-original.parquet' WHERE old_win IS NOT NULL;
CREATE TEMP TABLE dates AS
 SELECT a.bet_txid,a.bet_vout,a.threshold,a.discovery,a.chain_date,a.spend_date,a.payment_win,
    a.independent_win AS wager_win,p.earlier_win,
    CASE WHEN p.earlier_win IS NULL THEN 'other'
         WHEN p.earlier_win=a.payment_win THEN 'same_binary' ELSE 'reversal' END AS cohort,
    date_diff('day',a.chain_date::DATE,a.spend_date::DATE) AS day_difference,
    day_roll(a.spend_date::DATE,k.secret_key,a.bet_txid,a.bet_vout) AS spending_roll,
    CASE WHEN hour(a.spend_date)=0 THEN
      day_roll(a.spend_date::DATE-1,h.secret_key,a.bet_txid,a.bet_vout) END AS preceding_roll
 FROM 'history/chain/btc-outpoints.parquet' a LEFT JOIN previous p USING(bet_txid,bet_vout)
 LEFT JOIN verified k ON k.day=a.spend_date::DATE LEFT JOIN verified h ON h.day=a.spend_date::DATE-1
 WHERE a.direct AND a.payment_win IS NOT NULL;
CREATE TEMP VIEW compared AS
 SELECT *, CASE WHEN hour(spend_date)<>0 OR (spending_roll<threshold)=(preceding_roll<threshold)
         THEN spending_roll<threshold END AS settlement_win
 FROM dates;
SELECT checked(count(*)=6356405 AND count(wager_win)=6184837 AND countif(cohort='reversal')=47
 AND countif(cohort='same_binary')=4795896 AND countif(wager_win<>payment_win)=15289
 AND countif(day_difference=0 AND wager_win<>settlement_win)=0,'paired roll clocks for every comparable return')
 FROM compared;
COPY (
 SELECT cohort,discovery,day_difference,count(*) AS payments,count(wager_win) AS wager_known,
   count(settlement_win) AS settlement_known,countif(wager_win<>payment_win) AS original_conflicts,
   countif(settlement_win<>payment_win) AS settlement_conflicts,
   countif(wager_win IS NOT NULL AND settlement_win IS NOT NULL) AS paired,
   countif(wager_win=payment_win AND settlement_win=payment_win) AS both_agree,
   countif(wager_win<>payment_win AND settlement_win<>payment_win) AS neither_agrees,
   countif(wager_win=payment_win AND settlement_win<>payment_win) AS wager_only,
   countif(wager_win<>payment_win AND settlement_win=payment_win) AS settlement_only,
   countif(wager_win<>payment_win AND settlement_win IS NULL) AS original_conflict_unpaired,
   countif(wager_win IS NULL AND settlement_win IS NOT NULL) AS settlement_available_alone
 FROM compared GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-date-pairs.csv' (HEADER);
COPY (
 SELECT bet_txid,bet_vout,discovery,threshold,chain_date,spend_date,day_difference,earlier_win,payment_win,
    wager_win,settlement_win,spending_roll,preceding_roll
 FROM compared WHERE cohort='reversal' ORDER BY chain_date,bet_txid,bet_vout
) TO 'history/qa/btc-reversal-dates.csv' (HEADER);
COPY (
 SELECT threshold,discovery,day_difference,count(*) AS outputs,countif(earlier_win IS NOT NULL) AS earlier_labels,
   countif(payment_win=settlement_win) AS settlement_agrees,countif(payment_win<>settlement_win) AS settlement_disagrees,
   countif(settlement_win IS NULL) AS settlement_indeterminate
 FROM compared WHERE payment_win<>wager_win GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-conflict-dates.csv' (HEADER);
