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

SELECT CASE WHEN sum(streaks)=2444455 AND count(DISTINCT (chain,rule))=6
 AND bool_and(ahead+even_n+behind=streaks AND no_gain+stops+positive+ties+negative=streaks
 AND round(first_usd+later_usd,2)=round(result,2))
 THEN true ELSE error('Strategy totals disagree') END FROM strategies;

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
FROM sums JOIN strategies USING(chain) WHERE rule=2;

SELECT CASE WHEN count(*)=4 AND bool_and(min_pct<=pct AND pct<=max_pct)
 THEN true ELSE error('Allocation bounds disagree') END
FROM 'results/flows/revised/bounds.csv'
WHERE (side='funding' AND category='Earlier SatoshiDice payouts')
   OR (side='destinations' AND category='SatoshiDice');
