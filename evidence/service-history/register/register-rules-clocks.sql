CREATE TABLE markers AS FROM 'history/register/btc-markers.csv';
CREATE TABLE runs AS FROM 'history/register/btc-runs.csv';
CREATE TABLE clock_totals AS FROM 'history/register/btc-clock-coverage.csv';
CREATE VIEW blocks AS FROM 'history/register/btc-blocks.parquet';

-- The catalogue excludes the repeated all-address marker rows. Verify their counts before exporting.
WITH grouped AS (
 SELECT time_source,component,discovery,signal,sum(evidence) FILTER(threshold IS NOT NULL) AS by_address,
        sum(evidence) FILTER(threshold IS NULL) AS all_targets FROM markers GROUP BY ALL
)
SELECT check_rule(count(*)=44 AND bool_and(by_address IS NOT DISTINCT FROM all_targets),'Marker totals') FROM grouped;
WITH witnesses AS (
 SELECT time_source,component,discovery,sum(evidence) AS n FROM markers WHERE threshold IS NOT NULL GROUP BY ALL
), consecutive AS (
 SELECT time_source,component,discovery,sum(observations) AS m FROM runs GROUP BY ALL
)
SELECT check_rule(count(*)=8 AND bool_and(n IS NOT DISTINCT FROM m),'Runs versus markers')
 FROM witnesses FULL JOIN consecutive USING(time_source,component,discovery);

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,t.address AS betting_address,m.component,
        concat('btc-marker-',time_source,'-',partition_name(discovery),'-',m.threshold,'-',clean_id(signal)) AS rule_id,
        'observed' AS evidence_status,concat(time_source,'_',partition_name(discovery)) AS time_basis,
        first_at_height AS valid_from_utc,last_at_height AS valid_to_utc,
        first_height,last_height,m.threshold,h.gross AS effective_multiplier,
        h.fee AS payout_deduction_sats,'btc-markers.csv' AS source,
        concat(signal,'. ',evidence,' distinguishing payments. ',
          CASE WHEN signal='BTC-7/8/9' THEN 'The three candidates have identical gross returns and deductions.'
               WHEN signal='below 5430' THEN 'The return falls below both later floors.'
               WHEN m.component='loss_payment' THEN 'Observed amount in satoshis. A floor is inferred separately.'
               WHEN signal='BTC-3a' AND m.threshold=32768
                    THEN 'BTC-3 and BTC-3a both predict 1.96x. This marker distinguishes the rate only within the set using BTC-3a.'
               ELSE 'The indicated candidate matched within the set using BTC-3a in place of BTC-3.' END) AS note
 FROM markers m JOIN targets t USING(threshold)
 LEFT JOIN hypotheses h ON h.threshold=m.threshold AND h.code=if(signal='BTC-7/8/9','BTC-7',signal);

-- Adjacent informative blocks can be widely separated in height. Preserve repeated runs and mixed states.
INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,concat(component,'_run') AS component,
        concat('btc-run-',time_source,'-',partition_name(discovery),'-',component,'-',run_no) AS rule_id,
        'observed' AS evidence_status,concat(time_source,'_',partition_name(discovery)) AS time_basis,
        first_at_height AS valid_from_utc,last_at_height AS valid_to_utc,first_height,last_height,
        'btc-runs.csv' AS source,
        concat(states,'. ',observations,' payments in ',observed_blocks,' informative blocks.',
          if(contains(states,', '),' Mixed evidence in the same block.','')) AS note
 FROM runs;

WITH grouped AS (
 SELECT time_source,regime,timing_status,count(*) AS blocks,sum(payments) AS payments,
        sum(payments-discovery_payments) AS check_payments,min(height) AS first_height,max(height) AS last_height
 FROM blocks GROUP BY ALL
), remainder AS (
 (FROM grouped EXCEPT SELECT time_source,regime,timing_status,blocks,payments,check_payments,first_height,last_height FROM clock_totals)
 UNION ALL
 (SELECT time_source,regime,timing_status,blocks,payments,check_payments,first_height,last_height FROM clock_totals EXCEPT FROM grouped)
)
SELECT check_rule(count(*)=0,'Block aggregation') FROM remainder;
SELECT check_rule(count(*)=2 AND min(total)=4828612 AND max(total)=4828612
 AND min(held)=2414095 AND max(held)=2414095,'Clock populations')
 FROM (SELECT time_source,sum(payments) AS total,sum(check_payments) AS held FROM clock_totals GROUP BY ALL);

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'clock_coverage' AS component,
        concat('btc-clock-',time_source,'-',timing_status,'-',clean_id(coalesce(regime,'unknown'))) AS rule_id,
        CASE timing_status WHEN 'observed' THEN 'observed' WHEN 'bracketed' THEN 'inferred'
             ELSE 'unresolved' END AS evidence_status,concat(time_source,'_',timing_status) AS time_basis,
        first_at_height AS valid_from_utc,last_at_height AS valid_to_utc,first_height,last_height,
        CASE WHEN r.code IS NOT NULL THEN concat(r.loss_n,'/',r.loss_d) END AS loss_return_rate,
        r.minimum_return AS minimum_return_sats,r.fee AS payout_deduction_sats,
        'btc-clock-coverage.csv' AS source,
        concat(coalesce(regime,'Unknown'),'. ',blocks,' blocks with ',payments,' payments, including ',
               check_payments::BIGINT,' held out. Look up individual heights in btc-blocks.parquet.') AS note
 FROM clock_totals c LEFT JOIN rates r ON r.code=c.regime;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'unresolved_block' AS component,
        concat('btc-open-',time_source,'-',height) AS rule_id,'unresolved' AS evidence_status,
        concat(time_source,'_',timing_status) AS time_basis,block_utc AS valid_from_utc,block_utc AS valid_to_utc,
        height AS first_height,height AS last_height,'btc-blocks.parquet' AS source,
        concat(payments,' payments. Winning rate ',win_status,'. Loss minimum ',minimum_status,'. ',
               if(timing_status='gross_only','BTC-7, BTC-8 and BTC-9 share the gross return.','No unique rule.')) AS note
 FROM blocks WHERE timing_status NOT IN ('observed','bracketed');
