CREATE TABLE catalogue AS SELECT address,threshold FROM 'multipliers.csv';
CREATE TABLE sweeps AS FROM 'sweeps.csv';
CREATE VIEW c AS FROM 'history/chain/raw.parquet';
CREATE TABLE extra AS FROM 'history/chain/additional-keys.parquet';

SELECT checked(count(*)=6421710 AND count(DISTINCT(bet_txid,bet_vout))=6421710
  AND countif(n_target>1)=1497385 AND count(spend_id)=6406304,'server raw census') FROM c;

SELECT checked(count(*)=93918 AND bool_and(x.chain_id_num=c.chain_id_num AND x.address=c.address AND
   x.sent=c.sent AND x.bet_height=c.bet_height AND c.n_target=1 AND x.spend_hash IS NOT DISTINCT FROM c.spend_hash),
   'chain links for additional groups') FROM extra x JOIN c USING(bet_txid,bet_vout);

-- Direct evidence is reported even for a disputed cluster payment. A shared spend is never allocated pro rata.
COPY (
 WITH included AS (
    SELECT c.* EXCLUDE(spend_outputs,bet_time,spend_time),g.threshold,
       coalesce(x.cohort,'multiple_target_outputs') AS cohort,x.archive_payout,
       CASE WHEN s.spend IS NOT NULL THEN 'consolidation'
            WHEN c.spend_hash IS NULL THEN 'unspent'
            WHEN c.target_vins<>1 THEN 'shared_spend'
            WHEN c.marker_count>1 THEN 'conflicting_markers'
            WHEN c.requested_n>1 THEN 'several_recipient_outputs'
            WHEN c.marker_count=1 AND c.marker_n=1 AND c.marker_sats>0 THEN 'custom_recipient'
            WHEN c.marker_count=1 THEN 'marker_not_matched'
            WHEN c.first_n=1 AND c.first_sats>0 AND c.any_n=1 THEN 'first_input'
            WHEN c.any_n>1 THEN 'several_funding_outputs'
            WHEN c.any_n=1 AND c.any_sats>0 THEN 'other_input_only'
            ELSE 'unattributed' END AS link_status
    FROM c JOIN catalogue g USING(address)
    LEFT JOIN extra x USING(bet_txid,bet_vout)
    LEFT JOIN sweeps s ON s.spend=c.spend_hash
    WHERE c.n_target>1 OR x.cohort IS NOT NULL
 )
 SELECT *,CASE WHEN link_status IN ('custom_recipient','first_input') THEN requested_total END AS individual_sats,
      CASE WHEN cohort='two_recipient_outputs' AND requested_n=1 THEN archive_payout-requested_total END AS other_sats
 FROM included
) TO 'history/chain/fullchain-stage.parquet' (FORMAT PARQUET);

SELECT checked(count(*)=1591303 AND count(DISTINCT(bet_txid,bet_vout))=1591303
 AND countif(cohort='multiple_target_outputs')=1497385 AND countif(cohort='absent_from_archive')=93761
 AND countif(cohort='no_attributed_return')=139 AND countif(cohort='two_recipient_outputs')=18
 AND countif(link_status='consolidation')=721
 AND countif(individual_sats IS NOT NULL AND (target_vins<>1 OR requested_n<>1 OR marker_count>1))=0,
 'extra key coverage and attribution') FROM 'history/chain/fullchain-stage.parquet';

COPY (
 WITH batch AS (
    SELECT spend_hash,spend_id,spend_height,requested_id,count(*) AS target_payments,sum(sent) AS sent,
        max(target_vins) AS target_vins,max(requested_n) AS outputs_to_recipient,
        max(requested_total) AS paid_to_recipient,min(bet_height) AS earliest,max(bet_height) AS latest
    FROM c WHERE target_vins>1 GROUP BY ALL
 )
 SELECT b.*,s.spend IS NOT NULL AS known_sweep,
   CASE WHEN s.spend IS NULL AND requested_id IS NOT NULL AND outputs_to_recipient=1
      THEN paid_to_recipient=sent END AS principal_total
 FROM batch b LEFT JOIN sweeps s ON s.spend=b.spend_hash ORDER BY spend_id,requested_id
) TO 'history/chain/shared-recipients.parquet' (FORMAT PARQUET);

COPY (
 SELECT n_target=1 AS single,threshold,count(*) AS deposits,
 countif(spend_id IS NULL) AS unspent,countif(s.spend IS NOT NULL) AS swept,
 countif(target_vins>1 AND s.spend IS NULL) AS other_shared,
 countif(requested_n=1 AND target_vins=1 AND requested_total>0 AND marker_count=1) AS custom_output,
 min(bet_height) AS first_deposit,max(bet_height) AS last_deposit,
 max(bet_height) FILTER(target_vins=1 AND requested_n=1 AND requested_total>0) AS last_direct_wager,
 max(spend_height) FILTER(target_vins=1 AND requested_n=1 AND requested_total>0) AS last_direct_spend,
 countif(bet_height>414702 AND target_vins=1 AND requested_n=1 AND requested_total>0) AS after_wager,
 countif(spend_height>414707 AND target_vins=1 AND requested_n=1 AND requested_total>0) AS after_spend
 FROM c JOIN catalogue g USING(address) LEFT JOIN sweeps s ON c.spend_hash=s.spend
 GROUP BY ALL ORDER BY threshold,single DESC
) TO 'history/chain/all-address-coverage.csv' (HEADER);
