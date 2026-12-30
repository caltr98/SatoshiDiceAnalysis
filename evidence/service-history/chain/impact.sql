CREATE TABLE earlier AS
 SELECT bet_txid,bet_vout,'eligible' AS eligibility,original,old_win,dice_address AS address,
        stake_sats AS sent,block_height FROM 'btc-evidence-complete.parquet'
 UNION ALL SELECT bet_txid,bet_vout,eligibility,original,old_win,address,sent,block_height
 FROM 'history/chain/other-original.parquet';
CREATE VIEW u AS FROM 'history/chain/btc-outpoints.parquet';
SELECT checked(count(*)=4830565 AND count(DISTINCT (bet_txid,bet_vout))=4830565
 AND count(old_win)=4798048 AND countif(old_win=0)=2630314 AND countif(old_win=1)=2167734,
 'frozen sample') FROM earlier;
CREATE TEMP TABLE map AS
 SELECT e.*,u.threshold,u.cohort,u.linkage,u.spend_hash,u.spend_height,u.individual_sats,u.archive_sats,
        u.amount_status,u.payment_win,u.independent_win,u.matches_wager_rule,u.matches_spend_rule,
        u.bet_height=e.block_height AND u.address=e.address AND u.sent=e.sent AS same_key_data,
        CASE WHEN u.bet_txid IS NULL THEN 'archive_only'
             WHEN NOT u.direct THEN u.amount_status
             WHEN u.payment_win IS NULL THEN u.amount_status
             WHEN e.old_win IS NULL THEN 'previously_excluded_amount_binary'
             WHEN u.payment_win=e.old_win::BOOLEAN THEN 'same_binary'
             ELSE 'opposite_binary' END AS review
 FROM earlier e LEFT JOIN u USING(bet_txid,bet_vout);
SELECT checked(count(*)=4830565 AND countif(review='archive_only')=1 AND countif(NOT same_key_data)=0
  AND countif(review='archive_only' AND old_win IS NOT NULL)=0
  AND countif(review='consolidation' AND old_win=0)=169
  AND countif(old_win IS NOT NULL)=4798048,'historical and current keys') FROM map;
COPY (
 SELECT review,old_win,count(*) AS payments,countif(payment_win) AS amount_wins,countif(NOT payment_win) AS amount_losses,
     countif(independent_win=payment_win) AS corroborated,countif(independent_win<>payment_win) AS roll_disagrees,
     countif(matches_wager_rule) AS wager_clock_match,countif(matches_spend_rule) AS spend_clock_match
 FROM map WHERE old_win IS NOT NULL GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-previously-accepted.csv' (HEADER);
COPY (
 SELECT cohort,eligibility,original,review,linkage,amount_status,threshold,
     count(*) AS payments,countif(payment_win) AS amount_wins,countif(NOT payment_win) AS amount_losses,
     countif(independent_win=payment_win) AS corroborated,countif(independent_win<>payment_win) AS roll_disagrees,
     countif(matches_wager_rule) AS wager_clock_match,countif(matches_spend_rule) AS spend_clock_match
 FROM map GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-population-bridge.csv' (HEADER);
COPY (
 FROM map WHERE review<>'same_binary' OR (independent_win<>payment_win)
 ORDER BY review,block_height,bet_txid,bet_vout
) TO 'history/qa/btc-review.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
COPY (
 FROM map WHERE bet_txid IN (
 '211230249ac0354a0304c17669b191fcfd7d2781f0ef58f308ebd5e404acb2a0',
 '694d5eee52d3301525e72441693956c2e44f2440f4d1e7e8994047b71fb99b3e')
 ORDER BY block_height
) TO 'history/qa/btc-operator-examples.csv' (HEADER);
SELECT checked(count(*)=2 AND countif(individual_sats=5460)=2
 AND countif(spend_hash IN ('c787bc844d6093b94a3210576a8edbbe6cd2696535ea3d736ea4d0a748c77a2b',
 '862858890aca3acc7c42d6cd3f320e2f5c3803c9a5d398e1da5431ee112ef3c1'))=2,
 'October 2014 examples') FROM 'history/qa/btc-operator-examples.csv';
