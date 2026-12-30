#pragma once
#include "classify.hpp"

// Collapse only after computing the exact case for each outpoint. Rotation over
// schedule and rounding changes the prediction, never the comparison population.
inline constexpr char sample_for_reports[] = R"SQL(
CREATE TEMP TABLE eligible AS
SELECT period,threshold,strftime(bet_date,'%Y-%m') AS month_utc,
       CASE WHEN old_win IS NULL THEN 'previously_excluded' ELSE 'retained' END AS original_set,
       old_win,half_stake_win,independent_win,stake_sats,payout_sats,miner_fee_sats,
       menu_floor,menu_nearest,menu_ceiling,precise_floor,precise_nearest,precise_ceiling,
       menu_tie,precise_tie,loss_tie,loss_floor,loss_nearest,loss_ceiling,proposed
FROM results WHERE eligibility='eligible';
CREATE TEMP TABLE grid (
  schedule VARCHAR, rounding_rule VARCHAR, deduction BIGINT, period VARCHAR, threshold BIGINT,
  month_utc VARCHAR, original_set VARCHAR, independent_win INTEGER,
  payments BIGINT, exact_win BIGINT, above_win BIGINT, below_win BIGINT,
  loss_min1 BIGINT, loss_min5460 BIGINT, exact_refund BIGINT, equal_miner_fee BIGINT,
  wins BIGINT, losses BIGINT, refunds BIGINT, conflicts BIGINT, no_match BIGINT,
  win_ties BIGINT, loss_ties BIGINT, min_delta BIGINT,max_delta BIGINT
);
)SQL";

inline string trial(const string& rate,const string& round) {
    return "CREATE OR REPLACE TEMP VIEW comparison AS SELECT *, '"+rate+"' AS schedule, '"
        +round+"' AS rounding_rule,"+rate+"_"+round+" AS expected, loss_"+round
        +" AS lost, "+rate+"_tie AS win_tie FROM eligible;";
}

inline constexpr char add_grid[] = R"SQL(
INSERT INTO grid
WITH amounts AS (
 SELECT *,expected-payout_sats AS delta,
        labels_sats(stake_sats,payout_sats,expected,lost,deduction) AS mask
 FROM comparison CROSS JOIN (VALUES (0::BIGINT),(10000),(50000)) AS d(deduction)
)
SELECT schedule,rounding_rule,deduction,period,threshold,month_utc,original_set,independent_win,
       count(*),sum(delta=deduction),sum(delta<deduction),sum(delta>deduction),
       sum(payout_sats=greatest(1,lost-deduction)),sum(payout_sats=greatest(5460,lost-deduction)),
       sum(payout_sats=stake_sats-deduction),sum(miner_fee_sats=deduction),
       sum(mask=1),sum(mask=2),sum(mask=4),sum(mask IN (3,5,6,7)),sum(mask=0),
       sum(win_tie),sum(loss_tie),min(delta),max(delta)
FROM amounts GROUP BY ALL;
)SQL";

inline constexpr char audit_grid[] = R"SQL(
SELECT CASE WHEN count(*)=18 AND bool_and(n=(SELECT count(*) FROM eligible)) AND bool_and(ok)
            THEN true ELSE error('Incomplete comparison grid') END
FROM (SELECT schedule,rounding_rule,deduction,sum(payments) AS n,
      bool_and(exact_win+above_win+below_win=payments AND
               wins+losses+refunds+conflicts+no_match=payments) AS ok
      FROM grid GROUP BY ALL);
)SQL";

inline constexpr char deduction_summary[] = R"SQL(
COPY (
 SELECT g.period,g.month_utc,r.address,g.threshold,g.original_set,g.schedule,g.rounding_rule,g.deduction,
        sum(payments) AS payments,sum(exact_win) AS exact_winning_amount,
        sum(above_win) AS above_winning_amount,sum(below_win) AS below_winning_amount,
        sum(loss_min1) AS match_loss_min1,sum(loss_min5460) AS match_loss_min5460,
        sum(exact_refund) AS exact_refund,sum(equal_miner_fee) AS miner_fee_equal_to_deduction,
        sum(wins) AS win_only,sum(losses) AS loss_only,sum(refunds) AS refund_only,
        sum(conflicts) AS multiple_matches,sum(no_match) AS unmatched,
        sum(win_ties) AS win_half_satoshi,sum(loss_ties) AS loss_half_satoshi,
        min(min_delta) AS min_delta,max(max_delta) AS max_delta
 FROM grid g JOIN rules r USING(threshold)
 GROUP BY ALL ORDER BY period,month_utc,threshold DESC,original_set,schedule,rounding_rule,deduction
) TO 'deductions.csv' (HEADER);
)SQL";

inline constexpr char transition_summary[] = R"SQL(
COPY (
 SELECT period,threshold,dice_address,original,eligibility,disposition,possible,proposed,
        count(*) AS payments,sum(stake_sats) AS stake_sats,sum(payout_sats) AS recorded_sats,
        sum(retained_after_sweeps) AS previous_after_correction,
        count(*) FILTER(WHERE independent_win=1) AS roll_wins,
        count(*) FILTER(WHERE independent_win=0) AS roll_losses
 FROM results
 GROUP BY ALL ORDER BY period,threshold DESC,original,eligibility,disposition,possible,proposed
) TO 'classification-changes.csv' (HEADER);
)SQL";

inline constexpr char multiplier_summary[] = R"SQL(
COPY (
 WITH counts AS (
  SELECT threshold,count(*) AS observed_single_targets,sum(in_source) AS candidates,count(old_win) AS old_n,
         sum(retained_after_sweeps) AS corrected_n,count(*) FILTER(swept) AS swept_single_targets,
         count(*) FILTER(eligibility='eligible') AS individual_returns,
         count(*) FILTER(menu_delta IN (0,10000,50000)) AS exact_menu_any_fee,
         count(*) FILTER(precise_delta IN (0,10000,50000)) AS exact_precise_any_fee,
         count(*) FILTER(precise_delta IN (0,10000,50000) AND menu_delta NOT IN (0,10000,50000)) AS only_precise,
         count(*) FILTER(menu_delta IN (0,10000,50000) AND precise_delta NOT IN (0,10000,50000)) AS only_menu,
         count(*) FILTER(in_menu_limits=false) AS outside_menu_on_capture_day
  FROM results GROUP BY threshold
 )
 SELECT r.address,r.threshold,threshold/65536 AS win_probability,r.advertised,
        r.archived_edge_percent,r.archived_return_percent,r.menu_min_sats,r.menu_max_sats,
        model_numerator,model_denominator,model_numerator/model_denominator AS model_1_9_percent,
        model_applicable,IF(model_applicable,model_numerator/model_denominator,advertised) AS precise_schedule,
        c.* EXCLUDE(threshold)
 FROM rules r JOIN counts c USING(threshold) ORDER BY threshold DESC
) TO 'multipliers.csv' (HEADER);
)SQL";

inline constexpr char reference_rows[] = R"SQL(
CREATE TEMP VIEW validation_components AS
SELECT schedule,rounding_rule,deduction,period,threshold,original_set,independent_win,
       sum(payments) AS n,sum(wins) AS positive,sum(losses) AS negative,
       sum(refunds) AS refunds,sum(conflicts+no_match) AS unresolved,
       sum(exact_win+above_win) AS above_bound,sum(exact_win) AS exact_amount
FROM grid WHERE independent_win IS NOT NULL GROUP BY ALL
UNION ALL
SELECT 'half_stake','original',NULL,period,threshold,original_set,independent_win,
       count(*),sum(half_stake_win=1),sum(half_stake_win=0),0,0,sum(half_stake_win=1),NULL
FROM eligible WHERE independent_win IS NOT NULL GROUP BY ALL
UNION ALL
SELECT 'old_ledger','original',NULL,period,threshold,original_set,independent_win,
       count(*),sum(old_win=1),sum(old_win=0),0,0,NULL,NULL
FROM eligible WHERE independent_win IS NOT NULL AND old_win IS NOT NULL GROUP BY ALL
UNION ALL
SELECT 'compatible_only','floor',NULL,period,threshold,original_set,independent_win,
       count(*),sum(proposed='win_candidate'),sum(proposed='loss_candidate'),
       sum(proposed='refund_candidate'),sum(proposed='unresolved'),NULL,NULL
FROM eligible WHERE independent_win IS NOT NULL GROUP BY ALL;
)SQL";

inline constexpr char write_validation[] = R"SQL(
COPY (
 WITH metrics AS (
  SELECT schedule,rounding_rule,deduction,period,threshold,original_set,
         sum(n) AS reference_n,sum(IF(independent_win=1,n,0)) AS roll_wins,
         sum(IF(independent_win=0,n,0)) AS roll_losses,
         sum(positive+negative) AS classified,
         sum(IF(independent_win=1,positive,0)) AS true_wins,
         sum(IF(independent_win=0,negative,0)) AS true_losses,
         sum(IF(independent_win=0,positive,0)) AS false_wins,
         sum(IF(independent_win=1,negative,0)) AS false_losses,
         sum(refunds) AS refunds,sum(unresolved) AS unresolved,
         sum(above_bound) FILTER(independent_win=1) AS roll_wins_passing_lower_bound,
         sum(above_bound) FILTER(independent_win=0) AS roll_losses_passing_lower_bound,
         sum(exact_amount) FILTER(independent_win=1) AS exact_given_win,
         sum(exact_amount) FILTER(independent_win=0) AS exact_given_loss
  FROM validation_components
  GROUP BY schedule,rounding_rule,deduction,period,original_set,GROUPING SETS ((threshold),())
 )
 SELECT m.*,coalesce(r.address,'ALL') AS address,
        (false_wins+false_losses)/nullif(classified,0) AS disagreement_among_classified,
        classified/reference_n AS coverage
 FROM metrics m LEFT JOIN rules r USING(threshold)
 ORDER BY original_set,schedule,rounding_rule,deduction,threshold DESC NULLS FIRST
) TO 'roll-validation.csv' (HEADER);
)SQL";

inline void compare_variants(Database& db) {
    db.run(string(results_view)+catalog+sample_for_reports);
    for (string rate : {"menu","precise"})
        for (string round : {"floor","nearest","ceiling"})
            run_step(db,rate+" "+round,trial(rate,round)+add_grid);
    db.run(audit_grid);
}

inline void reports(Database& db) {
    if (fs::exists("multipliers.csv")) throw std::runtime_error("Reports already present");
    compare_variants(db);
    run_step(db,"Roll validation",string(reference_rows)+write_validation);
    run_step(db,"Deductions and labels",string(deduction_summary)+transition_summary);
    run_step(db,"Address comparison",multiplier_summary);
}
