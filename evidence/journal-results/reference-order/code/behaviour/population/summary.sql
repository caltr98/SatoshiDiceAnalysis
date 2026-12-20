CREATE OR REPLACE TEMP VIEW p AS SELECT * FROM '@S@/population.csv' WHERE cohort='all';
CREATE OR REPLACE TEMP VIEW c AS SELECT * FROM '@S@/concentration.csv' WHERE cohort='all';
CREATE OR REPLACE TEMP VIEW intervals AS SELECT * FROM '@S@/intervals.csv' WHERE cohort='all';
CREATE OR REPLACE TEMP TABLE report AS
SELECT p.chain_id,p.first_day,p.last_day,p.wagers,p.actors,p.stakes,
 round(p.median_stake_usd,2) AS median_usd,p.outcomes,p.wins,
 round(100*p.observed,2) AS observed_pct,round(100*p.expected,2) AS expected_pct,
 round(100*p.calibration_gap,3) AS gap_pp,round(100*g.lo,3) AS gap_lo,round(100*g.hi,3) AS gap_hi,
 p.financial_n, round(p.financial_stake_sats/1e8,2) AS turnover,
 round(p.financial_stake_usd)::BIGINT AS usd_stake,round(p.net_usd)::BIGINT AS net_usd,
 round(p.realized_native*100,2) AS return_native,round(p.realized_usd*100,2) AS return_usd,
 round(100*r.lo,2) AS return_lo,round(100*r.hi,2) AS return_hi,
 round(100*p.advertised_native,2) AS odds_native,round(100*p.advertised_usd,2) AS odds_usd,
 round(100*p.scheduled_native,2) AS rule_native,round(100*p.scheduled_usd,2) AS rule_usd,
 round(100*p.same_scheduled_realized_usd,2) AS observed_rule_usd,
 c.bettors,c.median_bets,round(c.top_one_pct*100,2) AS top_pct
FROM p,c,intervals g,intervals r WHERE g.measure='gap' AND r.measure='usd_roi';
COPY report TO '@S@/table.csv' (HEADER);
SELECT checked(count(*)=1 AND bool_and(wagers>=outcomes AND stakes>=financial_n AND actors>=bettors AND
  return_lo<=return_usd AND return_usd<=return_hi AND gap_lo<=gap_pp AND gap_pp<=gap_hi),'table values') FROM report;
SELECT checked(count(*)=1 AND sum(calibration_n)=(SELECT sum(bets) FROM '@S@/@C@-calibration.csv')
 AND sum(wins)=(SELECT sum(won) FROM '@S@/calibration.csv' WHERE era IS NULL)
 AND sum(outcomes)=sum(calibration_n),'calibration totals') FROM p;
SELECT checked(count(*)=1 AND bool_and(p.wagers=t.n AND p.actors=t.players AND p.outcomes=t.outcomes
 AND p.wins=t.wins AND p.stakes=t.stakes AND p.financial_n=t.results AND p.net_sats=t.net_sats
 AND p.financial_stake_sats=t.wagered AND p.played_sats=t.played),'ledger totals') FROM p,
 (SELECT count(*) n,count(DISTINCT actor) AS players,count(y) AS outcomes,sum(y) wins,
 count(b) stakes,count(net) results,sum(net) net_sats,sum(b) FILTER(net IS NOT NULL) wagered,
 sum(b) played FROM '@E@' WHERE executed) t;
