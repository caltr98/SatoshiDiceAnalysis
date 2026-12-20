CREATE OR REPLACE VIEW responses AS FROM '@C@/responses.parquet';
CREATE TEMP VIEW previous_sample AS FROM '../previous/history/study/@C@_utxo.parquet';
COPY (SELECT y,count(*) AS prior_bets,count(terminal) AS known_followup,countif(terminal IS NULL) AS unknown_followup,
 countif(terminal=1) AS no_later,100*avg(terminal) AS no_later_pct,countif(terminal=0) AS continued,
 count(next_b) AS next_stake,count(raise) AS compared,sum(raise) AS increases,
 countif(raise IS NOT NULL AND before_sats IS NOT NULL) AS adjusted_pairs,
 countif(raise IS NOT NULL AND before_sats IS NULL) AS unknown_prior_net,
 countif(terminal=0 AND next_b IS NULL) AS unclear_next_stake,
 countif(next_multi) AS next_multiple,countif(next_multi AND NOT complete) AS incomplete_multiple,
 countif(next_multi AND next_b IS NOT NULL) AS resolved_multiple,
 countif(next_multi AND next_b IS NOT NULL AND NOT complete) AS resolved_partial,
 countif(next_multi AND complete AND low_b<=b AND b<high_b) AS split_increase,
 countif(next_multi AND complete AND low_b<>high_b) AS mixed_stakes,
 countif(next_multi AND raise=1) AS multi_increases
 FROM responses GROUP BY y ORDER BY y) TO '@C@/next.csv' (HEADER);

CREATE TEMP TABLE eligible AS
WITH users AS (
 SELECT actor,count(raise) FILTER (y=0) AS losses,count(raise) FILTER (y=1) AS wins,
 avg(raise) FILTER (y=0) AS after_loss,avg(raise) FILTER (y=1) AS after_win
 FROM responses GROUP BY actor)
SELECT * FROM users WHERE losses>=5 AND wins>=5;
COPY (SELECT count(*) AS players,sum(losses) AS losses,sum(wins) AS wins,
 100*avg(after_loss) AS loss_pct,100*avg(after_win) AS win_pct,
 100*avg(after_loss-after_win) AS difference_pp
 FROM eligible) TO '@C@/players.csv' (HEADER);

COPY (SELECT count(p.id) AS original_n,count(r.id) AS revised_n,
 countif(r.id IS NULL) AS removed,countif(p.id IS NULL) AS added,
 countif(p.id IS NOT NULL AND r.id IS NOT NULL AND p.pos<>r.pos) AS changed_run_position,
 countif(p.id IS NOT NULL AND r.id IS NOT NULL AND p.before_sats IS DISTINCT FROM r.before_sats) AS changed_net,
 countif(p.next_id IS NOT NULL AND r.next_token IS DISTINCT FROM p.next_id) AS changed_successor,
 countif(p.next_id IS NOT NULL AND r.raise IS DISTINCT FROM p.raise) AS changed_answer,
 countif(r.raise IS NOT NULL AND p.raise IS NULL) AS new_response,
 countif(p.raise IS NOT NULL AND r.raise IS NULL) AS lost_response
 FROM previous_sample p FULL JOIN responses r ON p.id=r.id)
 TO '@C@/comparison.csv' (HEADER);
SELECT checked('@C@'<>'BTC' OR
 (removed+added+changed_run_position+changed_net+changed_successor+changed_answer+lost_response=0
 AND new_response=(SELECT sum(resolved_multiple) FROM '@C@/next.csv')),
 'BTC response changes outside multiple-output extension') FROM '@C@/comparison.csv';

COPY (SELECT y,count(terminal) AS known_followup,sum(terminal) AS no_later,
 count(raise) AS next_stake,sum(raise) AS increases,
 countif(raise IS NOT NULL AND before_sats IS NOT NULL) AS adjusted_pairs
 FROM previous_sample GROUP BY y ORDER BY y) TO '@C@/baseline.csv' (HEADER);
SELECT checked(count(*)=2 AND bool_and(known_followup=observed AND no_later=last_observed AND
 next_stake=continued AND increases=raised),'baseline table reconciliation')
 FROM '@C@/baseline.csv' t JOIN '../previous/history/study/@C@_utxo_all.csv' p USING(y)
 WHERE p.pos IS NULL;
WITH rates AS (
 SELECT actor,avg(raise) FILTER(y=0) AS l,avg(raise) FILTER(y=1) AS w
 FROM previous_sample GROUP BY actor
 HAVING count(raise) FILTER(y=0)>=5 AND count(raise) FILTER(y=1)>=5)
SELECT checked(count(*)=1 AND players=identities AND round(loss_pct,2)=round(100*p."left",2)
 AND round(win_pct,2)=round(100*p."right",2),'baseline players and rates')
 FROM (SELECT count(*) AS players,100*avg(l) AS loss_pct,100*avg(w) AS win_pct FROM rates)
 CROSS JOIN '../previous/history/study/pairs.csv' p
 WHERE sample='@C@_utxo' AND scheme='Chen' AND endpoint='raise' AND contrast='L-W'
 GROUP BY players,identities,loss_pct,win_pct,p."left",p."right";
