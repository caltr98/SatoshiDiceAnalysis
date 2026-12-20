CREATE VIEW facts AS FROM 'history/register/btc-evidence.parquet';
SELECT checked(count(*)=4828612 AND countif(discovery)=2414517 AND count(independent_win)=4672656
 AND countif((previous_wins|previous_losses|refund)=0)=233
 AND countif((expanded_wins|truncated_losses|refund)=0)=14
 AND countif((expanded_wins|truncated_losses|refund)=0 AND recipient_outputs<>2)=0
 AND countif(consistent_recipient AND (NOT height_equal OR NOT date_equal))=0,
 'source, split, time or original monetary identity') FROM facts;
COPY (
 SELECT discovery,payment_class,recipient_evidence,count(*) AS payments,
        countif(previous_wins<>expanded_wins) AS changed_winning_schedules,
        countif(previous_losses<>truncated_losses) AS changed_losing_schedules,
        countif((expanded_wins|truncated_losses|refund)=0) AS no_schedule,
        countif(wb<>0) AS at_least_one_lower_bound,
        countif(integer_wins>0) AS win_floor,countif(simple_wins>0) AS win_simple,
        countif(expanded_wins>0) AS win_expanded,countif(integer_losses>0) AS loss_floor,
        count(*) FILTER(independent_win) AS roll_wins,count(*) FILTER(NOT independent_win) AS roll_losses,
        countif(independent_win IS NULL) AS unknown_roll,
        countif(payment_win IS DISTINCT FROM independent_win AND payment_win IS NOT NULL AND independent_win IS NOT NULL) AS opposite
 FROM facts GROUP BY ALL ORDER BY payment_class,recipient_evidence,discovery DESC
) TO 'history/qa/btc-evidence.csv' (HEADER);

COPY (
 SELECT discovery,protocol,bet_date::DATE AS wager_day, count(*) AS comparable,
        countif(hash_only_win<>indexed_win) AS informative,
        countif(hash_only_win=payment_win) AS hash_only_correct,
        countif(indexed_win=payment_win) AS indexed_correct,
        countif(hash_only_win<>indexed_win AND hash_only_win=payment_win) AS hash_only_support,
        countif(hash_only_win<>indexed_win AND indexed_win=payment_win) AS indexed_support,
        min(block_height) FILTER(hash_only_win<>indexed_win AND hash_only_win=payment_win) AS first_hash_height,
        max(block_height) FILTER(hash_only_win<>indexed_win AND hash_only_win=payment_win) AS last_hash_height,
        min(block_height) FILTER(hash_only_win<>indexed_win AND indexed_win=payment_win) AS first_index_height,
        max(block_height) FILTER(hash_only_win<>indexed_win AND indexed_win=payment_win) AS last_index_height
 FROM facts WHERE payment_win IS NOT NULL AND hash_only_win IS NOT NULL AND indexed_win IS NOT NULL
 GROUP BY ALL ORDER BY wager_day,discovery DESC
) TO 'history/qa/btc-protocol-days.csv' (HEADER);

COPY (
 SELECT discovery,threshold,dice_address,payment_class,protocol,roll_status,
        count(*) AS returns,countif(independent_win) AS wins,countif(NOT independent_win) AS losses,
        countif(payment_win=independent_win) AS agree,countif(payment_win<>independent_win) AS disagree,
        countif(consistent_recipient) AS attributable,countif(old_win IS NOT NULL) AS earlier_binary,
        countif(old_win::BOOLEAN<>payment_win) AS changed_amount_label
 FROM facts GROUP BY ALL ORDER BY threshold,payment_class,protocol,roll_status,discovery DESC
) TO 'history/qa/btc-rolls.csv' (HEADER);
