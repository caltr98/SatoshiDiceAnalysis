-- Run from evidence/journal-results/reference-order.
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

-- Table 10 audits candidates. Every other main result uses the retained streaks.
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
 THEN true ELSE error('Reference sensitivity rows differ from main tables') END
FROM scenarios s JOIN strategies m USING(chain,rule) JOIN candidates c USING(chain,rule)
JOIN opening_targets o USING(chain,rule) LEFT JOIN selections t USING(chain,rule)
WHERE scenario='reference';

-- The variable-multiplier address scenario is a separate complete analysis.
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
 THEN true ELSE error('Step audits differ from the main strategy sample') END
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
