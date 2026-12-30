-- Evaluate outcomes at each clock without selecting a rule from the payment under test.
CREATE TEMP TABLE evaluated AS
 WITH long_form AS (
 SELECT 'wager' AS time_source,bet_height AS height,* FROM population
 UNION ALL SELECT 'spend',spend_height,* FROM population
 )
 SELECT t.*,b.rule_mask,b.regime,b.timing_status,b.win_status,b.minimum_status,
        b.rule_mask IS NOT NULL AND bit_count(b.rule_mask)=1 AS specific,
        t.payment_class NOT IN ('recipient_review','ambiguous','refund_like') AND t.paid>0 AND t.sent>0 AS non_refund,
        specific AND non_refund AS comparable,
        comparable AND t.independent_win IS NOT NULL AS with_roll,
        hit(t.expanded_wins,b.rule_mask) AS timed_win,
        hit(t.truncated_losses,b.rule_mask) AS timed_loss,
        hit(t.integer_wins,b.rule_mask) AS exact_win,
        hit(t.integer_losses,b.rule_mask) AS exact_loss,
        hit(t.lower_bits,b.rule_mask) AS bound_win,
        hit(t.simple_wins,b.rule_mask) AS simple_win,
        hit(t.nearest_wins,b.rule_mask) AS nearest_win,
        hit(t.ceiling_wins,b.rule_mask) AS ceiling_win,
        hit(t.nearest_losses,b.rule_mask) AS nearest_loss,
        hit(t.ceiling_losses,b.rule_mask) AS ceiling_loss
 FROM long_form t LEFT JOIN blocks b USING(time_source,height);

SELECT checked(count(*)=2*(4828612+1591303) AND countif(cohort='original_comparison' AND timing_status IS NULL)=0
  AND countif(discovery AND comparable AND with_roll AND independent_win IS NULL)=0,
  'timing join expanded the population') FROM evaluated;

-- The only validation denominator for a win/loss inferred independently from the roll
-- requires the original held-out flag, an interpretable amount and a unique named rule.
CREATE TEMP VIEW usable AS SELECT * FROM evaluated WHERE NOT discovery;
COPY (
 SELECT time_source,cohort,discovery,threshold,regime,timing_status,count(*) AS payments,
   countif(specific) AS rule_known,countif(payment_class='refund_like') AS principal_like,
   countif(payment_class='recipient_review') AS attribution_review,countif(payment_class='ambiguous') AS ambiguous,
   countif(comparable) AS tested_amounts,countif(comparable AND timed_win) AS winning_matches,
   countif(comparable AND timed_loss) AS losing_matches,
   countif(comparable AND NOT (timed_win OR timed_loss)) AS unexpected_amounts,
   countif(with_roll AND independent_win) AS reference_wins,
   countif(with_roll AND NOT independent_win) AS reference_losses,
   countif(with_roll AND independent_win AND timed_win) AS wins_confirmed,
   countif(with_roll AND NOT independent_win AND timed_loss) AS losses_confirmed,
   countif(with_roll AND independent_win AND timed_loss) AS win_roll_loss_amount,
   countif(with_roll AND NOT independent_win AND timed_win) AS loss_roll_win_amount,
   countif(with_roll AND NOT (timed_win OR timed_loss)) AS unrelated_amount,
   countif(comparable AND (exact_win OR exact_loss)) AS integer_matches,
   countif(comparable AND (nearest_win OR nearest_loss)) AS nearest_matches,
   countif(comparable AND (ceiling_win OR ceiling_loss)) AS ceiling_matches,
   countif(comparable AND (simple_win OR timed_loss)) AS simple_matches,
   countif(comparable AND bound_win) AS lower_bound_wins,
   countif(comparable AND timed_win AND NOT bound_win) AS wins_lost_by_bound,
   countif(comparable AND timed_loss AND bound_win) AS losses_over_bound
 FROM evaluated GROUP BY ALL ORDER BY time_source,cohort,threshold,regime,timing_status,discovery DESC
) TO 'history/qa/btc-validation.csv' (HEADER);

COPY (
 SELECT time_source,cohort,regime,timing_status,count(*) AS payments,
        countif(comparable) AS testable,countif(comparable AND (timed_win OR timed_loss)) AS reproduced,
        countif(comparable AND (exact_win OR exact_loss)) AS integer_matches,
        countif(comparable AND (simple_win OR timed_loss)) AS simple_matches,
        countif(comparable AND (nearest_win OR nearest_loss)) AS nearest_matches,
        countif(comparable AND (ceiling_win OR ceiling_loss)) AS ceiling_matches,
        countif(comparable AND timed_win AND NOT bound_win) AS below_integer_bound,
        countif(with_roll) AS testable_rolls,
        countif(with_roll AND if(independent_win,timed_win,timed_loss)) AS exact_by_roll,
        countif(with_roll AND if(independent_win,timed_loss,timed_win)) AS opposite_by_roll,
        countif(with_roll AND NOT(timed_win OR timed_loss)) AS other_by_roll
 FROM usable GROUP BY ALL ORDER BY time_source,cohort,regime,timing_status
) TO 'history/qa/btc-holdout.csv' (HEADER);

COPY (
 SELECT time_source,cohort,count(*) AS held_out,countif(specific) AS identified,
        countif(comparable) AS tested,countif(comparable AND (timed_win OR timed_loss)) AS matched,
        countif(comparable AND NOT(timed_win OR timed_loss)) AS mismatches,
        countif(comparable AND (exact_win OR exact_loss)) AS exact_floor,
        countif(comparable AND (simple_win OR timed_loss)) AS simplified,
        countif(comparable AND (nearest_win OR nearest_loss)) AS nearest,
        countif(comparable AND (ceiling_win OR ceiling_loss)) AS ceiling,
        countif(comparable AND timed_win AND NOT bound_win) AS below_integer_bound,
        countif(with_roll) AS reference,
        countif(with_roll AND if(independent_win,timed_win,timed_loss)) AS corroborated,
        countif(with_roll AND if(independent_win,timed_loss,timed_win)) AS opposite,
        countif(with_roll AND NOT(timed_win OR timed_loss)) AS other
 FROM usable GROUP BY ALL ORDER BY time_source,cohort
) TO 'history/qa/btc-holdout-totals.csv' (HEADER);

COPY (
 SELECT time_source,cohort,discovery,bet_txid,bet_vout,bet_height,spend_height,threshold,
        sent,paid,regime,timing_status,expanded_wins,truncated_losses,payment_class,independent_win
 FROM evaluated WHERE comparable AND NOT(timed_win OR timed_loss)
 ORDER BY time_source,cohort,bet_height,bet_txid,bet_vout
) TO 'history/qa/btc-timing-exceptions.csv' (HEADER);
