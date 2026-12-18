-- Optional cross-check for maintainers with the private historical reconstruction.
-- Run from its root. Use the complete census, before eligibility or ordering filters.
SET threads=2;
SET memory_limit='4GB';
CREATE OR REPLACE TEMP VIEW outputs AS
SELECT 'BTC' AS chain, bet_txid, bet_vout, multi, executed, y::BOOLEAN AS won,
       b,p,d,net,cash_net,f,r,a FROM 'ledger/BTC.parquet'
UNION ALL
SELECT 'BCH', bet_txid, bet_vout, multi, executed, y::BOOLEAN,
       b,p,d,net,cash_net,f,r,a FROM 'ledger/BCH.parquet';

SELECT CASE WHEN count(*)=count(DISTINCT (chain,bet_txid,bet_vout))
    AND count(*)=count(bet_txid) AND count(*)=count(bet_vout)
    AND count(*)=count(executed) AND count(*)=count(multi)
    AND countif(executed AND net IS NOT NULL AND net IS DISTINCT FROM p-b)=0
    THEN true ELSE error('Invalid output keys or betting result') END FROM outputs;

COPY (
  SELECT chain,multi,count(*) AS outputs,countif(executed) AS played,
         countif(executed AND won) AS wins,countif(executed AND NOT won) AS losses,
         countif(executed AND won IS NULL) AS unresolved,
         countif(NOT executed) AS not_established,
         CASE WHEN chain='BCH' THEN count(*) FILTER (executed AND won AND f>0) END AS refund_wins,
         CASE WHEN chain='BCH' THEN count(*) FILTER (executed AND NOT won AND f>0) END AS refund_losses,
         CASE WHEN chain='BCH' THEN count(*) FILTER (executed AND r>0) END AS reimbursements,
         CASE WHEN chain='BCH' THEN count(*) FILTER (executed AND a>0) END AS awards,
         count(b) FILTER (executed) AS known_stake,count(won) FILTER (executed) AS known_outcome,
         count(net) FILTER (executed) AS known_bet_net,count(cash_net) FILTER (executed) AS known_transfer_net
  FROM outputs GROUP BY chain,multi ORDER BY chain DESC,multi
) TO 'table2-ledger.csv' (HEADER);
