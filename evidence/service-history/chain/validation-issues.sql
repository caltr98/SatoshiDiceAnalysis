-- Agreement is conditional on both a binary payment and a determinate roll.
-- Keep roll-day and settlement-day information without selecting a day by the observed outcome.
CREATE TEMP VIEW agreement AS
 SELECT cohort,discovery,bet_txid,bet_vout,threshold,protocol,roll_status,link_status,
        bet_date,spend_date,bet_height,spend_height,paid,sent,payment_win,independent_win,
        bet_date::DATE AS utc_day,hour(bet_date) AS utc_hour,
        spend_date::DATE-bet_date::DATE AS days_to_spend,
        payment_win IS NOT NULL AND independent_win IS NOT NULL AS both_known,
        independent_win<>payment_win AS conflict
 FROM population;
SELECT checked(countif(conflict AND cohort='original_comparison')=8823
 AND countif(conflict AND cohort='absent_from_archive')=479
 AND countif(conflict AND cohort='multiple_target_outputs')=5987
 AND countif(conflict AND cohort IN ('no_attributed_return','two_recipient_outputs'))=0,
 'agreement reconciliation') FROM agreement;
COPY (
 SELECT cohort,protocol,discovery,utc_hour,days_to_spend,roll_status,count(*) AS payments,
        countif(both_known) AS testable,countif(conflict) AS conflicts,
        countif(conflict AND payment_win) AS amount_win_roll_loss,
        countif(conflict AND independent_win) AS amount_loss_roll_win
 FROM agreement GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-agreement-hour.csv' (HEADER);
COPY (
 SELECT cohort,protocol,discovery,utc_day,count(*) AS payments,countif(both_known) AS testable,
        countif(conflict) AS conflicts,countif(conflict AND payment_win) AS amount_win_roll_loss,
        countif(conflict AND independent_win) AS amount_loss_roll_win
 FROM agreement GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-agreement-day.csv' (HEADER);
COPY (
 SELECT cohort,protocol,discovery,link_status,count(*) AS payments,countif(both_known) AS testable,
        countif(conflict) AS conflicts,count(DISTINCT bet_txid) FILTER(conflict) AS transactions_with_conflict,
        countif(conflict AND utc_hour=0) AS midnight_hour,countif(conflict AND days_to_spend<>0) AS different_dates,
        countif(conflict AND payment_win) AS amount_win_roll_loss,
        countif(conflict AND independent_win) AS amount_loss_roll_win
 FROM agreement GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-agreement-source.csv' (HEADER);
COPY (
 SELECT cohort,discovery,bet_txid,bet_vout,threshold,bet_date,spend_date,bet_height,spend_height,
        protocol,roll_status,link_status,sent,paid,payment_win,independent_win
 FROM agreement WHERE conflict ORDER BY bet_height,bet_txid,bet_vout
) TO 'history/qa/btc-disagreements.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);

-- The earlier comparison and additional 0.980/p hypothesis use identical observations.
COPY (
 SELECT time_source,cohort,discovery,threshold,count(*) AS within_window,
   countif(comparable) AS tested,countif(comparable AND (timed_win OR timed_loss)) AS alternative_matches,
   countif(comparable AND hit(previous_wins|previous_losses,4)) AS original_matches,
   countif(comparable AND timed_win AND NOT hit(previous_wins,4)) AS only_alternative_win,
   countif(comparable AND timed_loss AND NOT hit(previous_losses,4)) AS only_alternative_loss,
   countif(comparable AND NOT(timed_win OR timed_loss) AND hit(previous_wins|previous_losses,4)) AS only_original,
   countif(comparable AND NOT(timed_win OR timed_loss) AND NOT hit(previous_wins|previous_losses,4)) AS neither,
   countif(with_roll) AS reference,countif(with_roll AND if(independent_win,timed_win,timed_loss)) AS alternative_by_roll,
   countif(with_roll AND hit(if(independent_win,previous_wins,previous_losses),4)) AS original_by_roll
 FROM evaluated WHERE regime='BTC-3a' GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-may-comparison.csv' (HEADER);

COPY (
 SELECT time_source,cohort,threshold,discovery,regime,count(*) AS n,countif(specific) AS identified,
    countif(comparable) AS tested,countif(comparable AND timed_win) AS winning_amounts,
    countif(comparable AND timed_win AND paid<=sent) AS win_at_or_below_stake,
    countif(comparable AND timed_loss) AS losing_amounts,
    countif(payment_class='refund_like') AS principal_like,countif(payment_class='ambiguous') AS ambiguous,
    countif(comparable AND bound_win) AS lower_bound,countif(comparable AND timed_win AND NOT bound_win) AS lower_bound_misses,
    countif(comparable AND NOT timed_win AND bound_win) AS bound_only,
    countif(with_roll) AS rolls,countif(with_roll AND if(independent_win,timed_win,timed_loss)) AS corroborated,
    countif(with_roll AND if(independent_win,timed_loss,timed_win)) AS opposite
 FROM evaluated WHERE threshold IN (1,64000) GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-extreme-thresholds.csv' (HEADER);

-- Explicitly report each comparison against the same paid observation.
COPY (
 SELECT cohort,discovery,time_source,regime,count(*) AS n,
   countif(comparable AND timed_win) AS binary64_win,countif(comparable AND timed_loss) AS binary64_loss,
   countif(comparable AND timed_win AND NOT bound_win) AS lower_bound_misses,
   countif(comparable AND bound_win AND NOT timed_win) AS lower_bound_extra,
   countif(comparable AND bound_win AND timed_loss) AS lower_bound_losses,
   countif(comparable AND timed_win AND NOT exact_win) AS binary64_only_wins,
   countif(comparable AND exact_win AND NOT timed_win) AS floor_only_wins,
   countif(comparable AND timed_loss AND NOT exact_loss) AS binary64_only_losses,
   countif(comparable AND exact_loss AND NOT timed_loss) AS floor_only_losses,
   countif(comparable AND timed_win AND paid<=sent) AS nonprofitable_win,
   countif(comparable AND timed_win AND paid*2<=sent) AS below_half,
   countif(comparable AND timed_loss AND paid*2>sent) AS over_half,
   countif(cohort='original_comparison' AND comparable AND old_win IS NOT NULL
       AND (timed_win OR timed_loss) AND old_win::BOOLEAN<>timed_win) AS old_binary_disagreement
 FROM evaluated GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-amount-methods.csv' (HEADER);
