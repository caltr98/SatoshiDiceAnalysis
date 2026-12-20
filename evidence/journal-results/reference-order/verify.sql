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

SELECT CASE WHEN sum(streaks)=1285599 AND count(DISTINCT (chain,rule))=6
 AND bool_and(ahead+even_n+behind=streaks AND no_gain+stops+positive+ties+negative=streaks
 AND round(first_usd+later_usd,2)=round(result,2))
 THEN true ELSE error('Strategy totals disagree') END FROM strategies;

-- Table 10 audits candidates. Every other main result uses the retained streaks.
CREATE TEMP VIEW candidates AS
SELECT 'BTC' AS chain,* FROM 'results/qa/BTC-candidates.csv'
UNION ALL SELECT 'BCH',* FROM 'results/qa/BCH-candidates.csv';

SELECT CASE WHEN sum(streaks)=2444455 AND count(DISTINCT (chain,rule))=6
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
 ELSE error('Flat Betting changed') END FROM strategies JOIN candidates USING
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

WITH labels AS (
 SELECT 'BTC' AS chain,* FROM 'results/qa/BTC-raises.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/qa/BCH-raises.csv'
), sums AS (
 SELECT chain,count(DISTINCT label) groups_n,sum(streaks) n,sum(ahead) a,
        sum(player_net) gain,sum(wagered) amount FROM labels GROUP BY chain
)
SELECT CASE WHEN count(*)=2 AND bool_and(groups_n=3 AND n=streaks AND a=ahead
 AND round(gain,2)=round(result,2) AND round(amount,2)=round(wagered,2))
 THEN true ELSE error('Martingale labels disagree') END
FROM sums JOIN candidates USING(chain) WHERE rule=2;

-- Table 10 partitions whole D'Alembert streaks, including bets shared with Flat Betting.
WITH labels AS (
 SELECT 'BTC' AS chain,* FROM 'results/qa/BTC-dalembert-raises.csv'
 UNION ALL SELECT 'BCH',* FROM 'results/qa/BCH-dalembert-raises.csv'
), sums AS (
 SELECT chain,count(*) groups_n,countif(label='Yes') yes_n,countif(label='No') no_n,
        sum(streaks) n,sum(ahead) a,sum(player_net) gain,sum(wagered) amount,
        countif(streaks IS NULL OR streaks<=0 OR ahead IS NULL OR ahead NOT BETWEEN 0 AND streaks
          OR wagered IS NULL OR wagered<=0 OR player_net IS NULL OR roi IS NULL
          OR round(100*player_net/wagered,2)<>round(roi,2)) invalid_n
 FROM labels GROUP BY chain
)
SELECT CASE WHEN count(*)=2 AND count(DISTINCT chain)=2
 AND bool_and(groups_n=2 AND yes_n=1 AND no_n=1 AND invalid_n=0 AND n=streaks AND a=ahead
 AND round(gain,2)=round(result,2) AND round(amount,2)=round(wagered,2))
 THEN true ELSE error('D''Alembert labels disagree') END
FROM sums JOIN candidates USING(chain) WHERE rule=3;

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
 THEN true ELSE error('Martingale overlap differs from the original calculation') END
FROM prior p JOIN flat_parts f USING(chain) WHERE f.rule=2 AND f.shared_flat;
