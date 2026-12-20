-- Run from evidence/journal-results/reference-order with DuckDB 1.5.5.
-- Ledger, flows, and prior transaction and address benchmarks (commit 2014a4c).
SET threads=2;
SET memory_limit='4GB';

CREATE TEMP VIEW cohorts AS
SELECT chain, sum(played) bets, sum(wins) wins, sum(known_stake) stakes,
       sum(known_bet_net) financial_n, sum(known_outcome) outcomes
FROM '../../payment-classification/table2.csv' GROUP BY chain;

SELECT CASE WHEN count(*)=2 AND sum(c.bets)=10729243
 AND bool_and(c.bets=p.wagers AND c.bets=f.bets AND c.stakes=p.stakes
 AND c.stakes=f.known_stakes AND c.wins=p.wins AND c.financial_n=p.financial_n
 AND c.outcomes=p.outcomes) THEN true ELSE error('Cohorts disagree') END
FROM cohorts c JOIN read_csv(['results/behaviour/population/BTC/table.csv',
 'results/behaviour/population/BCH/table.csv']) p ON p.chain_id=c.chain
JOIN 'results/flows/revised/controls.csv' f ON f.chain=c.chain;

SELECT CASE WHEN count(*)=2 AND max(bets)-min(bets)=10
 AND max(transactions)-min(transactions)=1 AND count(DISTINCT
 (known_stakes,stake_sats,payments,payment_sats,results,turnover_sats))=1
 THEN true ELSE error('BCH payment sensitivity differs') END
FROM 'results/flows/revised/BCH_variants.csv';

CREATE TEMP VIEW strategies AS
SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-streaks.csv'
UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-streaks.csv';

SELECT CASE WHEN sum(streaks)=1175458 AND count(DISTINCT (chain,rule))=6
 AND bool_and(ahead+even_n+behind=streaks AND no_gain+stops+positive+ties+negative=streaks
 AND round(first_usd+later_usd,2)=round(result,2))
 THEN true ELSE error('Strategy totals disagree') END FROM strategies;

-- Transaction-level candidates and eligibility, retained as benchmarks.
CREATE TEMP VIEW candidates AS
SELECT 'BTC' AS chain,* FROM 'results/qa/BTC-candidates.csv'
UNION ALL SELECT 'BCH',* FROM 'results/qa/BCH-candidates.csv';

SELECT CASE WHEN sum(streaks)=2422404 AND count(DISTINCT (chain,rule))=6
 AND bool_and(ahead+even_n+behind=streaks AND no_gain+stops+positive+ties+negative=streaks
 AND round(first_usd+later_usd,2)=round(result,2))
 THEN true ELSE error('Candidate totals disagree') END FROM candidates;

CREATE TEMP VIEW selections AS
SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-selection.csv'
UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-selection.csv';

CREATE TEMP VIEW decisions AS
SELECT 'BTC' AS chain,2 AS rule,* FROM 'results/qa/BTC-raises.csv'
UNION ALL SELECT 'BCH',2,* FROM 'results/qa/BCH-raises.csv'
UNION ALL SELECT 'BTC',3,* FROM read_csv('results/qa/BTC-dalembert-raises.csv',types={'label':'VARCHAR'})
UNION ALL SELECT 'BCH',3,* FROM read_csv('results/qa/BCH-dalembert-raises.csv',types={'label':'VARCHAR'});

WITH counts AS (
 SELECT chain,rule,sum(streaks) FILTER(label='No') no_n,
        sum(if(label='Unresolved',streaks,0)) unresolved_n
 FROM decisions GROUP BY chain,rule
)
SELECT CASE WHEN count(*)=4 AND count(DISTINCT (chain,rule))=4
 AND bool_and(t.candidates=c.streaks AND no_n=t.no_raise AND unresolved_n=t.unresolved
 AND t.candidates=t.no_raise+t.unresolved+t.retained AND t.retained=s.streaks
 AND d.streaks=s.streaks AND d.ahead=s.ahead AND d.wagered=s.wagered AND d.player_net=s.result
 AND s.ahead=s.stops+s.positive AND s.no_gain+s.stops+s.positive+s.ties+s.negative=s.streaks)
 THEN true ELSE error('Selected streaks differ from the Yes group') END
FROM selections t JOIN candidates c USING(chain,rule) JOIN strategies s USING(chain,rule)
JOIN counts USING(chain,rule) JOIN decisions d USING(chain,rule) WHERE label='Yes';

SELECT CASE WHEN count(*)=2 AND count(DISTINCT chain)=2 THEN true
 ELSE error('Flat Betting differs before and after the raise filter') END FROM strategies JOIN candidates USING
 (chain,rule,streaks,missing_payments,steps,bets,players,ahead,even_n,behind,wagered,result,
 median_sats,no_gain,stops,positive,ties,negative,first_usd,later_usd) WHERE rule=1;

WITH payments AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-payments.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-payments.csv'
)
SELECT CASE WHEN count(*)=6 AND count(DISTINCT (chain,rule))=6 AND bool_and(
 p.bets=s.bets AND p.distinct_bets=p.bets AND p.outcomes=p.bets AND p.incomplete_terms=0
 AND p.turnover_usd=s.wagered AND p.net_usd=s.result AND p.first_usd=s.first_usd
 AND p.later_usd=s.later_usd AND round(p.expected_usd+p.deviation_usd+p.difference_usd,2)=round(s.result,2))
 THEN true ELSE error('Payment decomposition differs') END
FROM payments p JOIN strategies s USING(chain,rule);

WITH endpoints AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/figures/BTC-endpoints.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/figures/BCH-endpoints.csv'
), targets AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-targets.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-targets.csv'
), paths AS (
 SELECT *,lag(reached) over(partition by chain,rule order by k) previous
 FROM endpoints
)
SELECT CASE WHEN count(*)=204 AND count(DISTINCT (chain,rule,k))=204
 AND bool_and(k BETWEEN 0 AND 33 AND reached=hits AND reached<=streaks
 AND 0<=at1 AND at1<=at10 AND at10<=at100 AND at100<=at1000 AND at1000<=reached
 AND if(k=0,reached=streaks-no_gain,reached<=previous))
 THEN true ELSE error('First passage totals differ') END
FROM paths JOIN targets USING(chain,rule,k) JOIN strategies USING(chain,rule) WHERE NOT side;

-- Aggregate each candidate once by chain, strategy and raise decision.
WITH sums AS (
 SELECT chain,rule,count(*) groups_n,count(DISTINCT label) distinct_n,
        countif(label='Yes') yes_n,countif(label='No') no_n,
        countif(label='Unresolved') unresolved_n,
        sum(streaks) n,sum(ahead) a,sum(player_net) gain,sum(wagered) amount,
        countif(streaks IS NULL OR streaks<=0 OR ahead IS NULL OR ahead NOT BETWEEN 0 AND streaks
          OR wagered IS NULL OR wagered<=0 OR player_net IS NULL OR roi IS NULL
          OR round(100*player_net/wagered,2)<>round(roi,2)) invalid_n
 FROM decisions GROUP BY chain,rule
)
SELECT CASE WHEN count(*)=4 AND count(DISTINCT (chain,rule))=4
 AND countif(groups_n=distinct_n AND groups_n=2+unresolved_n AND yes_n=1 AND no_n=1
 AND unresolved_n BETWEEN 0 AND 1 AND invalid_n=0 AND n=streaks AND a=ahead
 AND round(gain,2)=round(result,2) AND round(amount,2)=round(wagered,2))=4
 THEN true ELSE error('Progression labels disagree') END
FROM sums JOIN candidates USING(chain,rule);

-- An inconclusive search does not supply a yes or no answer.
WITH checks AS (
 SELECT 'BTC' AS chain,* FROM 'results/qa/BTC-certainty.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/qa/BCH-certainty.csv'
), audit AS (
 SELECT chain,rule,sum(streaks) total,
 sum(if(test<=3 AND raised,streaks,0)) yes_n,
 sum(if(test<=3 AND NOT raised,streaks,0)) no_n,
 sum(if(test IN (4,5),streaks,0)) unresolved_n,
 countif(coalesce(test BETWEEN 1 AND 5 AND raised IS NOT NULL AND streaks>0
 AND max_steps>=min_steps AND min_steps>=2,false))=count(*) AS all_valid
 FROM checks GROUP BY chain,rule
)
SELECT CASE WHEN count(*)=4 AND count(DISTINCT (chain,rule))=4
 AND countif(all_valid AND candidates=total AND retained=yes_n AND no_raise=no_n
 AND unresolved=unresolved_n)=4 THEN true ELSE error('Certification totals disagree') END
FROM audit FULL JOIN selections USING(chain,rule);

SELECT CASE WHEN count(*)=4 AND bool_and(min_pct<=pct AND pct<=max_pct)
 THEN true ELSE error('Allocation bounds disagree') END
FROM 'results/flows/revised/bounds.csv'
WHERE (side='funding' AND category='Earlier SatoshiDice payouts')
   OR (side='destinations' AND category='SatoshiDice');

-- Compare the two disjoint sets of bets with each full progression.
CREATE TEMP VIEW flat_parts AS
SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-flat-overlap.csv'
UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-flat-overlap.csv';

SELECT CASE WHEN count(*)=8 AND count(DISTINCT (chain,rule,shared_flat))=8
 AND countif(shared_flat IS NULL OR rule NOT IN (2,3) OR bets IS NULL OR bets<=0
 OR turnover_usd IS NULL OR turnover_usd<=0 OR net_usd IS NULL OR return_pct IS NULL
 OR round(100*net_usd/turnover_usd,2)<>round(return_pct,2))=0
 THEN true ELSE error('Invalid Flat Betting comparison') END FROM flat_parts;

WITH totals AS (
 SELECT chain,rule,sum(bets) n,sum(turnover_usd) wagered_usd,sum(net_usd) gain
 FROM flat_parts GROUP BY chain,rule
)
SELECT CASE WHEN count(*)=4 AND bool_and(n=bets AND round(wagered_usd,2)=round(wagered,2)
 AND round(gain,2)=round(result,2)) THEN true ELSE error('Overlap totals disagree') END
FROM totals JOIN strategies USING(chain,rule);

WITH prior AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-overlap.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-overlap.csv'
)
SELECT CASE WHEN count(*)=2 AND bool_and(p.bets=f.bets AND round(p.shared,2)=round(f.net_usd,2))
 THEN true ELSE error('Martingale overlap differs between the two calculations') END
FROM prior p JOIN flat_parts f USING(chain) WHERE f.rule=2 AND f.shared_flat;

-- Count the four complete analyses independently. A membership may occur in multiple scenarios.
CREATE TEMP VIEW scenarios AS
SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-sensitivity.csv'
UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-sensitivity.csv';

SELECT CASE WHEN count(*)=24 AND count(DISTINCT (chain,scenario,rule))=24
 AND countif(coalesce(scenario IN ('reference','latest','shuffled','address')
 AND rule IN (1,2,3) AND missing_payments>=0 AND no_raise>=0 AND unresolved>=0
 AND candidates=streaks+missing_payments+no_raise+unresolved
 AND missing_steps>=2*missing_payments AND (missing_payments>0 OR missing_steps=0)
 AND (rule<>1 OR (no_raise=0 AND unresolved=0))
 AND streaks>0 AND players BETWEEN 1 AND streaks AND bets>=2*streaks
 AND ahead BETWEEN 0 AND streaks AND reached BETWEEN 0 AND streaks
 AND wagered>0 AND isfinite(wagered) AND isfinite(result) AND result>=-wagered,false))=24
 THEN true ELSE error('Incomplete or inconsistent sensitivity results') END FROM scenarios;

CREATE TEMP VIEW opening_targets AS
WITH grid AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-grid.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-grid.csv'
), hits AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/figures/BTC-endpoints.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/figures/BCH-endpoints.csv'
)
SELECT chain,rule,reached FROM hits JOIN grid USING(chain,k) WHERE target=1;

SELECT CASE WHEN count(*)=6 AND count(DISTINCT (chain,rule))=6
 AND countif(s.streaks=m.streaks AND s.ahead=m.ahead AND s.bets=m.bets AND s.players=m.players
 AND s.missing_payments=m.missing_payments AND s.candidates=c.streaks+c.missing_payments
 AND s.reached=o.reached AND s.wagered=m.wagered AND s.result=m.result
 AND (rule=1 OR (s.no_raise=t.no_raise AND s.unresolved=t.unresolved)))=6
 THEN true ELSE error('Reference sensitivity rows differ from transaction-level tables') END
FROM scenarios s JOIN strategies m USING(chain,rule) JOIN candidates c USING(chain,rule)
JOIN opening_targets o USING(chain,rule) LEFT JOIN selections t USING(chain,rule)
WHERE scenario='reference';

-- The historical address scenario is a separate complete analysis.
SELECT CASE WHEN count(*)=2 AND countif(
 (chain='BTC' AND streaks=768367 AND bets=3634567 AND ahead=350294 AND reached=271739)
 OR (chain='BCH' AND streaks=172506 AND bets=1149314 AND ahead=99383 AND reached=93327))=2
 THEN true ELSE error('Address-level Flat Betting differs from the sensitivity report') END
FROM scenarios WHERE scenario='address' AND rule=1;

-- The tolerance audit includes steps in incomplete Flat Betting streaks.
-- Each missing streak has at least two steps and is excluded from financial totals.
WITH qa AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-qa.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-qa.csv'
), bands AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-bands.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-bands.csv'
)
SELECT CASE WHEN count(*)=6 AND count(DISTINCT (chain,rule))=6 AND countif(
 NOT q.side AND NOT b.side AND q.bad_steps=0 AND q.mismatches=0
 AND b.outside_band=0 AND q.streaks=s.streaks
 AND b.steps=s.steps+x.missing_steps)=6
 THEN true ELSE error('Step audits differ from the transaction-level strategy sample') END
FROM qa q JOIN bands b USING(chain,rule) JOIN strategies s USING(chain,rule)
JOIN scenarios x USING(chain,rule) WHERE x.scenario='reference';

-- The sorter includes interruptions. Eligibility covers the same player histories.
WITH audits AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-order-audit.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-order-audit.csv'
), coverage AS (
 SELECT 'BTC' AS chain, sum(steps) n FROM 'results/strategy/BTC-eligibility.csv' WHERE player
 UNION ALL SELECT 'BCH', sum(steps) FROM 'results/strategy/BCH-eligibility.csv' WHERE player
)
SELECT CASE WHEN count(*)=4 AND count(DISTINCT (chain,scenario))=4
 AND count(DISTINCT (chain,paths_verified))=2 AND countif(
 scenario IN ('latest','shuffled') AND transactions=n AND changed BETWEEN 1 AND transactions
 AND blocks_sorted BETWEEN 0 AND transactions AND paths_verified>0)=4
 THEN true ELSE error('Ordering coverage differs between tie-breakers') END
FROM audits JOIN coverage USING(chain);

SELECT CASE WHEN count(*)=1 AND countif(total=c.bets AND ambiguous=4517927
 AND affected_player_blocks=485847 AND round(100.0*ambiguous/total,2)=71.08)=1
 THEN true ELSE error('BTC ambiguity estimate differs from reported population') END
FROM 'results/strategy/BTC-ambiguity.csv' CROSS JOIN cohorts c WHERE chain='BTC';

-- The band test counts steps whose multiplier differs from the opening
-- multiplier. A streak with such a step contributes only once to switched.
WITH switches AS (
 SELECT 'BTC' AS chain,* FROM 'results/qa/BTC-switches.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/qa/BCH-switches.csv'
), bands AS (
 SELECT 'BTC' AS chain,* FROM 'results/strategy/BTC-bands.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/strategy/BCH-bands.csv'
)
SELECT CASE WHEN count(*)=6 AND count(DISTINCT (chain,rule))=6
 AND countif(t.streaks=s.streaks AND t.switched BETWEEN 0 AND s.streaks
 AND b.changed_odds BETWEEN t.switched AND b.steps-s.streaks-x.missing_payments
 AND (t.switched>0 OR x.missing_payments>0 OR b.changed_odds=0))=6
 THEN true ELSE error('Multiplier changes disagree with strategy totals') END
FROM switches t JOIN strategies s USING(chain,rule) JOIN bands b USING(chain,rule)
JOIN scenarios x USING(chain,rule) WHERE x.scenario='reference';

-- Rebuild the public comparison tables in memory using the two aggregate
-- comparison queries. Compare every output row without writing to disk.
create macro checked(ok, msg) as if(coalesce(ok,false),true,error(msg));

-- Output-level matching under three different transaction orders.
create macro tagged(pattern) as table
 select split_part(parse_filename(filename),'-',1) as ordering,
 split_part(parse_filename(filename),'-',2) as chain,* exclude(filename)
 from read_csv(pattern,filename=true);
create temp view matched as from tagged('results/matching/*-*-summary.csv');
create temp view retained as from tagged('results/matching/*-*-recovery.csv');
create temp view edges as from tagged('results/matching/*-*-matches.csv');
create temp view ambiguity as from tagged('results/matching/*-*-ambiguity.csv');
create temp view totals as from tagged('results/matching/*-*-overlap.csv');
create temp view certs as from tagged('results/matching/*-*-certification.csv');
create temp view targets as from tagged('results/matching/*-*-targets.csv');
create temp view prior as select 'BTC' as chain,* from 'results/matching/BTC-published.csv'
 union all select 'BCH',* from 'results/matching/BCH-published.csv';
create temp view endpoint as select 'BTC' as chain,* from 'results/matching/BTC-published-endpoints.csv'
 union all select 'BCH',* from 'results/matching/BCH-published-endpoints.csv';
create or replace macro strat(i) as ['Flat Betting','Martingale','D''Alembert'][i];
select checked(count(*)=18 and count(distinct(chain,ordering,rule))=18
 and countif(ordering<>scenario or streaks+unresolved+no_raise+missing_payments<>candidates
 or players>streaks or reached>streaks or ahead>streaks or bets<2*streaks)=0,'coverage') from matched;
select checked(count(*)=24 and count(distinct(chain,scenario,rule))=24,'published rows') from prior;
select checked(count(*)=18 and countif(new_bets<>m.bets or new_bets<>r.bets or
 old_bets<>p.bets or old_bets<>both_bets+removed or new_bets<>both_bets+added
 or mixed_odds_bets>added or verified_bets_in_uncertain_tx>added
 or tied_pairs_with_retained_link>pairs_with_retained_link or tied_pairs_with_retained_link>tied_after_cost
 or pairs_with_retained_link>multiple_maximum or multiple_maximum>multibet_pairs
 or multiple_maximum>linked_pairs or linked_pairs>pairs or streaks_with_tied_pair>m.streaks
 or streaks_with_mixed_odds_tx>m.streaks or streaks_with_uncertain_tx>m.streaks)=0,'coverage of recovered bets')
 from matched m join totals using(chain,ordering,rule)
 join retained r using(chain,ordering,rule) join edges using(chain,ordering,rule)
 join ambiguity using(chain,ordering,rule) join prior p using(chain,scenario,rule);
with counts as (
 select chain,ordering,rule,sum(streaks) n,
 sum(if(test<=3 and reference_raise,streaks,0)) yes_n,
 sum(if(test<=3 and not reference_raise,streaks,0)) no_n,
 sum(if(test>=4,streaks,0)) unresolved_n from certs group by all
)
select checked(count(*)=12 and countif(n<>candidates-missing_payments or yes_n<>streaks
 or no_n<>no_raise or unresolved_n<>unresolved)=0,'certification') from counts join matched using(chain,ordering,rule);
with steps as (
 select *,lag(reached) over(partition by chain,ordering,rule order by k) previous_reached from targets
)
select checked(count(*)=612 and count(distinct(chain,ordering,rule,k))=612
 and countif(t.reached>previous_reached or t.reached>t.streaks or t.streaks<>m.streaks
 or (target=1 and t.reached<>m.reached) or before_raise>t.reached or at1>at10 or at10>at100
 or at100>at1000 or at1000>t.reached)=0,'targets') from steps t join matched m using(chain,ordering,rule);
with rebuilt as (
 with populations as (
  select 'published' as method,* from prior
  union all by name select 'matching' as method,* exclude(ordering,even_n,never_ahead,stopped_at_first_gain,median_capital_sats) from matched
 )
 select chain,scenario,method,strat(rule) as strategy,candidates,missing_payments,no_raise,unresolved,
 streaks,bets,players,wagered as wagered_usd,result as net_usd,100*result/wagered as return_pct,
 ahead,100*ahead/streaks as ahead_pct,reached,100*reached/streaks as target_pct
 from populations order by chain desc,rule,scenario,method
), published_table as (from 'results/matching/comparison.csv')
select checked(count(*)=0,'Discrepancy in results/matching/comparison.csv') from (
  (from rebuilt except all from published_table) union all
  (from published_table except all from rebuilt)
);
with rebuilt as (
 select chain,ordering,strat(rule) as strategy,streaks,r.bets as matched_bets,
 old_bets as published_bets,both_bets,added,removed,mixed_odds_bets,streaks_with_mixed_odds_tx,
 verified_bets_in_uncertain_tx,streaks_with_uncertain_tx,pairs,multibet_pairs,linked_pairs,
 multiple_maximum,tied_after_cost,pairs_with_retained_link,tied_pairs_with_retained_link,
 streaks_with_tied_pair,links,same_address
 from matched join totals using(chain,ordering,rule) join retained r using(chain,ordering,rule)
 join edges using(chain,ordering,rule) join ambiguity using(chain,ordering,rule)
 order by chain desc,rule,ordering
), published_table as (from 'results/matching/recovery.csv')
select checked(count(*)=0,'Discrepancy in results/matching/recovery.csv') from (
  (from rebuilt except all from published_table) union all
  (from published_table except all from rebuilt)
);
with rebuilt as (
 select t.chain,ordering,strat(t.rule) as strategy,t.k,target,t.streaks,t.reached,t.at1,t.at10,t.at100,t.at1000,
 if(t.rule=1,null,t.before_raise) as before_first_raise,
 if(ordering='reference',p.streaks,null) as published_streaks,e.reached as published_reached,
 e.at1 as published_at1,e.at10 as published_at10,e.at100 as published_at100,e.at1000 as published_at1000
 from targets t join prior p on t.chain=p.chain and t.rule=p.rule and t.ordering=p.scenario
 left join endpoint e on t.chain=e.chain and t.rule=e.rule and t.k=e.k and t.ordering='reference'
 order by t.chain desc,t.rule,ordering,t.k
), published_table as (from 'results/matching/targets.csv')
select checked(count(*)=0,'Discrepancy in results/matching/targets.csv') from (
  (from rebuilt except all from published_table) union all
  (from published_table except all from rebuilt)
);
select checked(count(*)=612 and count(published_streaks)=204 and count(published_reached)=204,'target comparison')
 from 'results/matching/targets.csv';

-- All four matching rules crossed with the three transaction orders.
-- Aggregate-only checks, run independently of the input ledger.
create macro collect(pattern) as table
 select split_part(parse_filename(filename),'-',1) as variant,
 split_part(parse_filename(filename),'-',2) as ordering,
 split_part(parse_filename(filename),'-',3) as chain,* exclude(filename)
 from read_csv(pattern,filename=true);
create temp view results as from collect('results/matching-variants/*-*-*-summary.csv');
create temp view matches as from collect('results/matching-variants/*-*-*-matches.csv');
create temp view comparison as from collect('results/matching-variants/*-*-*-links.csv');
create temp view recovery as from collect('results/matching-variants/*-*-*-recovery.csv');
create temp view endpoints as from collect('results/matching-variants/*-*-*-targets.csv');
create temp view checks as from collect('results/matching-variants/*-*-*-certification.csv');
create temp view flags as from collect('results/matching-variants/*-*-*-ambiguity.csv');
create temp view previous as from 'results/matching-variants/published.csv';
create or replace macro strat(i) as ['Flat Betting','Martingale','D''Alembert'][i];

select checked(count(*)=72 and count(distinct(variant,ordering,chain,rule))=72
 and countif(ordering<>scenario or variant not in ('original','reverse','hash','accuracy')
 or ordering not in ('reference','latest','shuffled') or chain not in ('BTC','BCH')
 or rule not between 1 and 3 or streaks+unresolved+no_raise+missing_payments<>candidates
 or ahead>streaks or reached>streaks or bets<2*streaks)=0,'coverage') from results;
select checked(count(*)=54 and countif(a.old_bets<>o.bets or a.old_links<>m.links or
 a.old_streaks<>o.streaks or a.new_bets<>v.bets or a.new_links<>n.links or a.new_streaks<>v.streaks
 or common_bets>least(old_bets,new_bets) or common_links>least(old_links,new_links)
 or common_kept_links>least(old_kept_links,new_kept_links)
 or identical_streaks>least(old_streaks,new_streaks)
 or (a.rule=1 and (m.links<>n.links or n.linked_pairs<>m.linked_pairs or n.multiple_maximum<>m.multiple_maximum))
 or (a.rule=1 and a.variant<>'accuracy' and n.same_address<>m.same_address))=0,'link or baseline mismatch')
from comparison a join results v using(variant,ordering,chain,rule)
join matches n using(variant,ordering,chain,rule)
join (from results where variant='original') o using(ordering,chain,rule)
join (from matches where variant='original') m using(ordering,chain,rule);
with counts as (
 select variant,chain,ordering,rule,sum(streaks) n,
 sum(if(test<=3 and reference_raise,streaks,0)) yes_n,
 sum(if(test<=3 and not reference_raise,streaks,0)) no_n,
 sum(if(test>=4,streaks,0)) unresolved_n from checks group by all
)
select checked(count(*)=48 and countif(n<>candidates-missing_payments or yes_n<>streaks
 or no_n<>no_raise or unresolved_n<>unresolved)=0,'certification') from counts join results using(variant,chain,ordering,rule);
select checked(count(*)=72 and countif(tied_pairs_with_retained_link>pairs_with_retained_link
 or pairs_with_retained_link>multiple_maximum or tied_pairs_with_retained_link>tied_after_cost
 or tied_after_cost>multiple_maximum or multiple_maximum>multibet_pairs or linked_pairs>pairs
 or streaks_with_tied_pair>streaks or streaks_with_mixed_odds_tx>streaks)=0,'ambiguity or recovery')
from matches join flags using(variant,chain,ordering,rule)
join recovery using(variant,chain,ordering,rule) join results using(variant,chain,ordering,rule,bets);
with ordered as (
 select *,lag(reached) over(partition by variant,chain,ordering,rule order by k) previous_reached from endpoints
)
select checked(count(*)=2448 and count(distinct(variant,chain,ordering,rule,k))=2448
 and countif(t.reached>previous_reached or t.reached>t.streaks or t.streaks<>r.streaks
 or (target=1 and t.reached<>r.reached) or before_raise>t.reached or at1>at10 or at10>at100
 or at100>at1000 or at1000>t.reached)=0,'target mismatch')
 from ordered t join results r using(variant,chain,ordering,rule);
with rebuilt as (select chain,ordering,variant,strat(rule) strategy,r.candidates,r.missing_payments,r.no_raise,r.unresolved,
 r.streaks,bets,players,r.wagered wagered_usd,r.result net_usd,100*r.result/r.wagered as return_pct,
 ahead,100*ahead/r.streaks as ahead_pct,r.reached,100*r.reached/r.streaks as target_pct,at1,
 100*at1/r.streaks as at1_pct,if(rule=1,null,before_raise) as before_first_raise,
 p.streaks as published_streaks,100*p.result/p.wagered as published_return_pct
 from results r join endpoints t using(variant,chain,ordering,rule)
 join (select chain,scenario as ordering,rule,streaks,result,wagered from previous) p using(chain,ordering,rule)
 where target=1 order by chain desc,rule,ordering,variant), published_table as (from 'results/matching-variants/comparison.csv')
select checked(count(*)=0,'Discrepancy in results/matching-variants/comparison.csv') from (
  (from rebuilt except all from published_table) union all
  (from published_table except all from rebuilt)
);
with rebuilt as (select chain,ordering,variant,strat(rule) strategy,old_links,new_links,common_links,
 old_kept_links,new_kept_links,common_kept_links,old_streaks,new_streaks,identical_streaks,
 old_bets,new_bets,common_bets,new_bets-common_bets added,old_bets-common_bets removed
 from comparison order by chain desc,rule,ordering,variant), published_table as (from 'results/matching-variants/membership.csv')
select checked(count(*)=0,'Discrepancy in results/matching-variants/membership.csv') from (
  (from rebuilt except all from published_table) union all
  (from published_table except all from rebuilt)
);
with rebuilt as (select chain,ordering,variant,strat(rule) strategy,k,target,streaks,reached,at1,at10,at100,at1000,
 if(rule=1,null,before_raise) as before_first_raise from endpoints order by chain desc,rule,ordering,variant,k), published_table as (from 'results/matching-variants/targets.csv')
select checked(count(*)=0,'Discrepancy in results/matching-variants/targets.csv') from (
  (from rebuilt except all from published_table) union all
  (from published_table except all from rebuilt)
);
with rebuilt as (select chain,ordering,variant,strat(rule) strategy,pairs,multibet_pairs,linked_pairs,multiple_maximum,
 tied_after_cost,tied_pairs_with_retained_link,streaks_with_tied_pair,streaks_with_mixed_odds_tx,
 mixed_odds_bets,verified_bets_in_uncertain_tx,streaks_with_uncertain_tx
 from matches join flags using(variant,chain,ordering,rule) join recovery using(variant,chain,ordering,rule)
 order by chain desc,rule,ordering,variant), published_table as (from 'results/matching-variants/ambiguity.csv')
select checked(count(*)=0,'Discrepancy in results/matching-variants/ambiguity.csv') from (
  (from rebuilt except all from published_table) union all
  (from published_table except all from rebuilt)
);

-- Shared transaction benchmarks must agree with the archived strategy analysis.
select checked(count(*)=0,'Transaction benchmarks differ') from (
 (from scenarios except all from prior) union all (from prior except all from scenarios)
 union all (from scenarios except all from previous) union all (from previous except all from scenarios)
);
select checked(count(*)=0,'Original histories differ between comparisons') from (
 (from matched except all select * exclude(variant) from results where variant='original')
 union all
 (select * exclude(variant) from results where variant='original' except all from matched)
);

-- Main journal results. A step in an individual streak is one betting output.
CREATE TEMP VIEW individual AS
SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-streaks.csv'
UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-streaks.csv';

SELECT checked(count(*)=6 AND count(DISTINCT(chain,rule))=6 AND sum(s.streaks)=1611885
 AND countif(s.streaks=m.streaks AND s.bets=m.bets AND s.steps=s.bets
 AND s.players=m.players AND s.missing_payments=m.missing_payments
 AND s.wagered=m.wagered AND s.result=m.result AND s.ahead=m.ahead
 AND s.even_n=m.even_n AND s.no_gain=m.never_ahead AND s.stops=m.stopped_at_first_gain
 AND s.median_sats=m.median_capital_sats AND s.ahead+s.even_n+s.behind=s.streaks
 AND s.no_gain+s.stops+s.positive+s.ties+s.negative=s.streaks
 AND s.ahead=s.stops+s.positive AND round(s.first_usd+s.later_usd,2)=round(s.result,2))=6,
 'Individual streaks differ from original reference matching')
FROM individual s JOIN matched m USING(chain,rule) WHERE m.ordering='reference';

WITH payments AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-payments.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-payments.csv'
), audit AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-qa.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-qa.csv'
), changes AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-switches.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-switches.csv'
)
SELECT checked(count(*)=6 AND count(DISTINCT(chain,rule))=6 AND countif(
 p.bets=s.bets AND p.distinct_bets=p.bets AND p.outcomes=p.bets AND p.incomplete_terms=0
 AND p.turnover_usd=s.wagered AND p.net_usd=s.result AND p.first_usd=s.first_usd
 AND p.later_usd=s.later_usd AND round(p.expected_usd+p.deviation_usd+p.difference_usd,2)=round(s.result,2)
 AND a.streaks=s.streaks AND NOT a.side AND a.bad_steps=0 AND a.mismatches=0
 AND c.streaks=s.streaks AND c.switched BETWEEN 0 AND c.streaks)=6,
 'Individual payment or replay discrepancy')
FROM individual s JOIN payments p USING(chain,rule)
JOIN audit a USING(chain,rule) JOIN changes c USING(chain,rule);

WITH grid AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-grid.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-grid.csv'
), figures AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/figures/BTC-endpoints.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/figures/BCH-endpoints.csv'
), hits AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-targets.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-targets.csv'
)
SELECT checked(count(*)=204 AND count(DISTINCT(chain,rule,k))=204 AND countif(
 NOT h.side AND t.target=g.target AND f.reached=h.hits AND t.reached=h.hits
 AND t.at1=f.at1 AND t.at10=f.at10 AND t.at100=f.at100 AND t.at1000=f.at1000
 AND (k<>0 OR t.reached=s.streaks-s.no_gain))=204,'Individual first passages differ')
FROM targets t JOIN figures f USING(chain,rule,k) JOIN hits h USING(chain,rule,k)
JOIN grid g USING(chain,k) JOIN individual s USING(chain,rule)
WHERE t.ordering='reference';

WITH parts AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-flat-overlap.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-flat-overlap.csv'
), totals AS (
 SELECT chain,rule,count(*) rows_n,count(DISTINCT shared_flat) groups_n,
 sum(bets) n,sum(turnover_usd) stake,sum(net_usd) profit,
 sum(if(shared_flat,bets,0)) common_bets,sum(if(shared_flat,net_usd,0)) common_gain,
 countif(bets>0 AND turnover_usd>0 AND round(100*net_usd/turnover_usd,2)=round(return_pct,2)) ok
 FROM parts GROUP BY chain,rule
), overlap_audit AS (
 SELECT 'BTC' AS chain,* FROM 'results/individual/BTC-overlap.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/individual/BCH-overlap.csv'
)
SELECT checked(count(*)=4 AND count(DISTINCT(chain,rule))=4 AND countif(
 t.rows_n=2 AND t.groups_n=2 AND t.ok=2 AND t.n=s.bets AND round(t.stake,2)=round(s.wagered,2)
 AND round(t.profit,2)=round(s.result,2) AND (rule=3 OR
 (rule=2 AND a.bets=t.common_bets AND round(a.shared,2)=round(t.common_gain,2))))=4,
 'Individual Flat Betting overlap differs')
FROM totals t JOIN individual s USING(chain,rule) JOIN overlap_audit a USING(chain);
