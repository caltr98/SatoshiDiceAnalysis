CREATE TEMP TABLE m AS
 SELECT e.chain_id,e.id,e.actor,e.game,e.era,e.day,e.h,e.status,e.money_status,e.multi,e.y::INT y,e.b,e.d,
 e.net,e.p,e.alt_net,e.cash_net,e.f,e.r,e.a,e.price,e.cash_value,e.prob,e.prob_lo,e.prob_hi,e.pi,e.pi_low,e.pi_high,e.m_num,e.m_den,
 e.sched_win,e.sched_loss,e.q,e.eligible,
 e.b::HUGEINT*e.price AS stake_value, e.net::HUGEINT*e.price AS net_value,
 e.alt_net::HUGEINT*e.price AS other_value,e.b IS NOT NULL AND e.net IS NOT NULL AS known,
 e.y IS NOT NULL AND e.prob IS NOT NULL AS calibrated,
 e.net IS NOT NULL AND e.prob IS NOT NULL AND e.m_num IS NOT NULL AND e.b IS NOT NULL AS advertised,
 advertised AND e.sched_win IS NOT NULL AND e.sched_loss IS NOT NULL AS scheduled,
 e.b*(e.prob*e.m_num/e.m_den-1) AS no_fee_net,
 e.prob*e.sched_win+(1-e.prob)*e.sched_loss-e.b AS rule_net
 FROM all_events e WHERE e.executed;
SELECT checked(count(*)>0 AND countif(actor IS NULL OR price IS NULL OR y NOT IN (0,1)
 OR (b IS NOT NULL AND (b<1 OR b>d)) OR (net IS NOT NULL AND (b IS NULL OR p IS NULL OR net<>p-b)))=0,
 'invalid stake, outcome or amount for executed game') FROM m;
CREATE TEMP TABLE scopes AS
 SELECT id,'all' cohort FROM m UNION ALL SELECT id,IF(multi,'multiple','single') FROM m;
CREATE TEMP TABLE owner_sums AS
 SELECT cohort,actor,count(*) AS n,count(y) AS outcomes,countif(calibrated) AS cal_n,
 sum(y) FILTER(calibrated) AS wins,sum(prob) FILTER(calibrated) AS expected,
 sum((y-prob)*(y-prob)) FILTER(calibrated) AS brier_sum,
 countif(known) AS valued,sum(b) AS played,sum(stake_value) AS volume_value,
 sum(b) FILTER(known) AS net_denom,sum(net) AS profit,
 sum(stake_value) FILTER(known) AS numeraire,sum(net_value) AS profit_value,
 sum(cash_value) AS transfers, sum(d::HUGEINT*price) FILTER (cash_value IS NOT NULL) AS gross_value
 FROM m JOIN scopes USING(id) GROUP BY ALL;
CREATE TEMP TABLE ratio_cluster AS
 SELECT cohort,actor,measure,num,den FROM owner_sums CROSS JOIN LATERAL
 (VALUES ('win_rate',wins::DOUBLE,cal_n::DOUBLE),('gap',wins-expected,cal_n),
 ('native_roi',profit,net_denom),('usd_roi',profit_value,numeraire),
 ('cash_roi',transfers,gross_value)) AS r(measure,num,den)
 WHERE num IS NOT NULL AND den>0;
COPY (
 WITH totals AS (SELECT cohort,measure,count(*) groups_n,sum(num)/sum(den) AS estimate,sum(den) AS norm
  FROM ratio_cluster GROUP BY ALL),
 units AS (SELECT *,num-estimate*den AS u FROM ratio_cluster JOIN totals USING(cohort,measure)),
 results AS (SELECT cohort,measure,estimate,groups_n,sqrt(groups_n/(groups_n-1)*sum(u*u))/norm AS se
  FROM units GROUP BY cohort,measure,estimate,groups_n,norm)
 SELECT '@C@' AS chain_id,*,estimate-1.959963984540054*se AS lo,estimate+1.959963984540054*se AS hi
 FROM results ORDER BY ALL) TO '@OUT@/intervals.csv' (HEADER);
COPY (
 SELECT '@C@' chain_id,cohort,min(day) AS first_day,max(day) AS last_day,count(*) AS wagers,
 count(DISTINCT actor) AS actors,count(y) AS outcomes,countif(y=1) AS wins,
 countif(calibrated) AS calibration_n,avg(y) FILTER(calibrated) AS observed,
 avg(prob) FILTER(calibrated) AS expected,avg(y-prob) FILTER(calibrated) AS calibration_gap,
 avg((y-prob)^2) FILTER(calibrated) AS brier,avg(prob_lo) FILTER(calibrated) AS expected_low,
 avg(prob_hi) FILTER(calibrated) AS expected_high,count(b) AS stakes,sum(d) AS submitted_sats,
 sum(b) AS played_sats,sum(stake_value)/1e20 AS played_usd,median(stake_value)/1e20 AS median_stake_usd,
 count(net) AS financial_n,sum(net) AS net_sats,sum(net_value)/1e20 AS net_usd,
 sum(b) FILTER (known) AS financial_stake_sats,sum(stake_value) FILTER (known)/1e20 AS financial_stake_usd,
 sum(net)/sum(b) FILTER (known) AS realized_native,sum(net_value)/sum(stake_value) FILTER (known) AS realized_usd,
 count(alt_net) AS alternate_n,sum(alt_net) AS alt_net_sats,sum(other_value)/1e20 AS alt_net_usd,
 count(cash_net) AS cash_n,sum(cash_net) AS cash_sats,sum(cash_value)/1e20 AS cash_usd,
 sum(f) AS refund_sats,sum(r) AS reimbursement_sats,sum(a) AS award_sats,
 countif(advertised) AS advertised_n,sum(no_fee_net) FILTER(advertised)/sum(b) FILTER(advertised) AS advertised_native,
 sum(no_fee_net*price) FILTER(advertised)/sum(stake_value) FILTER(advertised) AS advertised_usd,
 sum(net_value) FILTER(advertised)/sum(stake_value) FILTER(advertised) AS same_advertised_realized_usd,
 countif(scheduled) AS scheduled_n,sum(rule_net) FILTER(scheduled)/sum(b) FILTER(scheduled) AS scheduled_native,
 sum(rule_net*price) FILTER(scheduled)/sum(stake_value) FILTER(scheduled) AS scheduled_usd,
 sum(net_value) FILTER(scheduled)/sum(stake_value) FILTER(scheduled) AS same_scheduled_realized_usd
 FROM m JOIN scopes USING(id) GROUP BY cohort ORDER BY cohort) TO '@OUT@/population.csv' (HEADER);
COPY (
 WITH ranked AS (SELECT cohort,actor,n,played,volume_value,row_number() OVER (PARTITION BY cohort ORDER BY volume_value,actor) k,
 count(*) OVER (PARTITION BY cohort) AS total FROM owner_sums WHERE volume_value IS NOT NULL)
 SELECT '@C@' chain_id,cohort,count(*) AS bettors,median(n) AS median_bets, quantile_cont(n,0.9) AS p90,
 countif(n=1) AS one_bet,countif(n>1) AS repeat_bettors,avg((n=1)::INT) AS single_share,
 sum((2*k-total-1)*volume_value)/(count(*)::HUGEINT*sum(volume_value)) AS gini,
 sum(volume_value) FILTER (WHERE k>total-ceil(0.01*total))/sum(volume_value) AS top_one_pct,
 sum(volume_value) FILTER (WHERE k>total-10)/sum(volume_value) AS top_ten,
 sum(volume_value::DOUBLE*volume_value)/(sum(volume_value)::DOUBLE^2) AS hhi
 FROM ranked GROUP BY ALL ORDER BY cohort) TO '@OUT@/concentration.csv' (HEADER);
COPY (
 WITH cells AS (SELECT game,era,actor,count(*) bets,sum(y) wins,sum(prob) AS expected,
  sum(prob_lo) AS lo_exp,sum(prob_hi) AS hi_exp
  FROM m WHERE calibrated GROUP BY GROUPING SETS ((game,era,actor),(game,actor))),
 center0 AS (SELECT *,sum(wins-expected) OVER k/sum(bets) OVER k AS gap FROM cells WINDOW k AS (PARTITION BY game,era))
 SELECT '@C@' AS chain_id,game,era,count(*) AS groups_n,sum(bets) AS wagers,sum(wins) AS won,
 sum(wins)/sum(bets) AS win_rate,sum(expected)/sum(bets) AS mix,
 sum(lo_exp)/sum(bets) AS low_mix,sum(hi_exp)/sum(bets) AS high_mix,100*gap AS gap_pp,
 if(count(*)>1,100*sqrt(count(*)/(count(*)-1)*sum((wins-expected-gap*bets)^2))/sum(bets),NULL) AS se_pp,
 gap_pp-1.959963984540054*se_pp AS lo,gap_pp+1.959963984540054*se_pp AS hi
 FROM center0 GROUP BY game,era,gap ORDER BY ALL) TO '@OUT@/calibration.csv' (HEADER);
COPY (SELECT '@C@' AS chain_id,era,game,year(day) yr,multi,count(*) wagers,count(y) AS outcomes,countif(y=1) wins,
 sum(b) played_sats,sum(d) submitted_sats,sum(stake_value)/1e20 AS played_usd,
 sum(net) net_sats,sum(net_value)/1e20 AS net_usd,count(net) paid,
 countif(calibrated) AS calibrated,avg(y-prob) FILTER(calibrated) AS gap,avg((y-prob)^2) FILTER(calibrated) AS brier,
 sum(no_fee_net*price) FILTER(advertised)/1e20 AS advertised_usd,sum(rule_net*price) FILTER(scheduled)/1e20 AS scheduled_usd
 FROM m GROUP BY GROUPING SETS ((era,game,multi),(year(day),multi),(era,multi),(game,multi))
 ORDER BY ALL) TO '@OUT@/by-period.csv' (HEADER);
