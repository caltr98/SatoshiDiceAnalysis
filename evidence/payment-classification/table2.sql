SET threads=2;
SET memory_limit='4GB';

-- Input group sizes are independent of whether any bet was accepted.
CREATE OR REPLACE TEMP VIEW census AS
SELECT 'BTC' AS chain, multi, sum(games) AS outputs,
       sum(games) FILTER (executed) AS played, sum(decided) AS classified
FROM 'BTC-census.csv' GROUP BY multi
UNION ALL
SELECT 'BCH', population='multiple', candidates, games, known_results
FROM 'BCH-summary.csv' WHERE population IN ('single','multiple');

CREATE OR REPLACE TEMP VIEW populations AS
SELECT chain_id AS chain, cohort='multiple' AS multi, wagers, wins, outcomes,
       stakes, financial_n, cash_n
FROM read_csv_auto(['BTC-population.csv','BCH-population.csv'])
WHERE cohort IN ('single','multiple');

CREATE OR REPLACE TEMP VIEW payment_counts AS
SELECT multi, sum(games) AS n, sum(outcomes) AS classified,
       sum(played) AS known_stake, sum(monetary_games) AS known_net,
       sum(monetary_transfers) AS known_cash, sum(repayments) AS reimbursements,
       sum(prizes) AS awards, sum(refund_sats) AS refunded,
       sum(repayment_sats) AS reimbursed, sum(prize_sats) AS awarded
FROM 'BCH-components.csv' GROUP BY multi;

-- Counts of documented components only. BTC has no independent component flags.
CREATE OR REPLACE TEMP TABLE result AS
SELECT c.chain, c.multi, c.outputs, c.played, p.wins, p.outcomes-p.wins AS losses,
       p.wagers-p.outcomes AS unresolved, c.outputs-p.wagers AS not_established,
       r.refund_wins, r.refund_losses, m.reimbursements, m.awards,
       p.stakes AS known_stake, p.outcomes AS known_outcome,
       p.financial_n AS known_bet_net, p.cash_n AS known_transfer_net
FROM census c JOIN populations p USING(chain,multi)
LEFT JOIN 'BCH-refunds.csv' r ON c.chain='BCH' AND c.multi=r.multi
LEFT JOIN payment_counts m ON c.chain='BCH' AND c.multi=m.multi;

SELECT CASE WHEN count(*)=4 AND count(DISTINCT (chain,multi))=4
  AND bool_and(played=wagers AND classified=outcomes AND wins BETWEEN 0 AND outcomes
      AND outcomes<=played AND played<=outputs AND stakes<=played AND financial_n<=stakes AND cash_n<=played)
  THEN true ELSE error('Population or output discrepancy') END
FROM census JOIN populations USING(chain,multi);

SELECT CASE WHEN count(*)=2 AND bool_and(
    o.outputs=t.outputs AND o.executions=t.played AND o.wins=t.wins AND o.losses=t.losses
    AND m.n=t.played AND m.known_stake=t.known_stake AND m.known_net=t.known_bet_net
    AND m.known_cash=t.known_transfer_net AND m.classified=t.known_outcome
    AND r.refunded=m.refunded AND o.refunds=m.refunded AND o.later=m.reimbursed
    AND o.prizes=m.awarded AND e.refunded=m.refunded AND e.reimbursed=m.reimbursed
    AND e.excess=e.refunded+e.reimbursed+e.unreturned
    AND r.refund_wins=e.wins AND r.refund_losses+m.reimbursements=e.losses)
  THEN true ELSE error('BCH reconstruction discrepancy') END
FROM result t JOIN payment_counts m USING(multi) JOIN 'BCH-refunds.csv' r USING(multi)
JOIN (SELECT * FROM 'BCH-excess.csv' WHERE reason='operator_cap') e USING(multi)
JOIN (SELECT multi,sum(outputs) outputs,sum(executions) executions,sum(wins) wins,
             sum(losses) losses,sum(immediate_sats) refunds,sum(later_sats) later,sum(prize_sats) prizes
      FROM 'BCH-reconciliation.csv' GROUP BY multi) o USING(multi)
WHERE t.chain='BCH';


-- Apply the 365 single-output corrections. The historical draw-only losses
-- in BCH-changes.csv do not supply payment evidence.
UPDATE result AS t SET refund_wins=t.refund_wins+c.refunds,
 known_stake=t.known_stake+c.stakes, known_bet_net=t.known_bet_net+c.net,
 known_transfer_net=t.known_transfer_net+c.cash
FROM (SELECT sum(added_refund_wins) AS refunds, sum(added_stakes) AS stakes,
             sum(added_net) AS net, sum(added_cash) AS cash
      FROM 'BCH-changes.csv' WHERE NOT multi) c
WHERE t.chain='BCH' AND NOT t.multi;

-- Recover new wins and known payments separately. The ten off-schedule
-- transfers identify neither the accepted stake nor the ordinary prize.
CREATE TEMP VIEW receipts AS
SELECT sum(games) FILTER (kind='unknown') AS wins,
       sum(games) FILTER (kind='unknown' AND NOT off_schedule) AS stakes,
       sum(games) FILTER (NOT off_schedule) AS net,
       sum(games) AS transfers
FROM '../journal-results/reference-order/results/qa/attribution.csv';

UPDATE result AS t SET played=t.played+r.wins, wins=t.wins+r.wins,
 not_established=t.not_established-r.wins, known_outcome=t.known_outcome+r.wins,
 known_stake=t.known_stake+r.stakes, known_bet_net=t.known_bet_net+r.net,
 known_transfer_net=t.known_transfer_net+r.transfers
FROM receipts r WHERE t.chain='BCH' AND t.multi;

-- The one later reimbursement was for a loss with no immediate refund.
UPDATE result SET refund_losses=refund_losses+reimbursements WHERE chain='BCH';
ALTER TABLE result DROP COLUMN reimbursements;

SELECT CASE WHEN count(*)=2 AND bool_and(t.outputs=q.candidates AND t.played=q.bets
 AND t.wins=q.wins AND t.losses=q.losses AND t.unresolved=q.uncertain
 AND t.known_stake=q.stakes AND t.known_bet_net=q.results
 AND t.known_transfer_net=q.settlements AND q.seed_only=0)
 THEN true ELSE error('Revised BCH ledger discrepancy') END
FROM result t JOIN '../journal-results/reference-order/results/qa/ledger.csv' q USING(multi)
WHERE t.chain='BCH' AND q.filename='ledger/BCH.parquet';

SELECT CASE WHEN sum(played)=10729243 AND bool_and(played+not_established=outputs AND wins+losses=known_outcome
 AND known_outcome+unresolved=played AND known_bet_net<=known_stake AND known_stake<=played
 AND known_transfer_net<=played) THEN true ELSE error('Final totals differ') END FROM result;

COPY (FROM result ORDER BY chain DESC,multi) TO 'table2.csv' (HEADER);
