CREATE TABLE notices AS FROM read_csv('announcements/announcements.csv',all_varchar=true)
 WHERE game='BTC Classic';
CREATE TABLE limits AS FROM 'history/limits/notices.csv';
CREATE TABLE episodes AS FROM 'history/limits/report_checks.csv';
CREATE TABLE bands AS FROM 'history/limits/amounts.csv';
SELECT check_rule(count(*)=107 AND count(DISTINCT message_id)=97 AND count(url)=107,
 'BTC Classic notices') FROM notices;

-- Only the dated menu and the archived rules supply UTC captures. The forum clock has no verified offset.
INSERT INTO rules BY NAME
 WITH entries AS (
   SELECT *,CASE WHEN post_no IN ('499','526') THEN 64000
                 WHEN post_no='4119' OR subject IN ('Last supported ordinary settlement','Next payment','Separate payment')
                 THEN 48000 END AS target,
          CASE WHEN source_type IN ('Archived rules','Archived menu','Payment evidence')
               THEN posted_or_observed END AS observed_utc
   FROM notices
 )
 SELECT 'BTC' AS chain,address AS betting_address,
        CASE WHEN source_type='Payment evidence' THEN 'payment_record'
             WHEN source_type='Archived menu' THEN 'menu_capture'
             WHEN source_type='Archived rules' THEN 'settlement_rules'
             ELSE 'forum_notice' END AS component,
        concat('btc-notice-',coalesce(message_id,concat(substr(posted_or_observed,1,10),'-',clean_id(subject)))) AS rule_id,
        CASE WHEN source_type='Community report' OR subject='Separate payment' THEN 'unresolved'
             WHEN source_type='Payment evidence' THEN 'observed' ELSE 'documented' END AS evidence_status,
        CASE WHEN source_type='Payment evidence' THEN 'observation_date'
             WHEN observed_utc IS NOT NULL THEN 'snapshot' ELSE 'forum_display' END AS time_basis,
        observed_utc AS valid_from_utc,observed_utc AS valid_to_utc,threshold,
        CASE WHEN post_no IN ('879','1190','1701') THEN 1000000 END AS minimum_stake_sats,
        CASE WHEN post_no='251' OR subject='Settlement rules' THEN '1/200' END AS loss_return_rate,
        CASE WHEN post_no='251' OR subject='Settlement rules' THEN 1 END AS minimum_return_sats,
        CASE WHEN post_no IN ('234','251') OR subject='Settlement rules' THEN 50000
             WHEN post_no='1784' THEN 10000 END AS payout_deduction_sats,
        CASE WHEN post_no='1755' THEN 'Full refunds in batches for below-minimum payments'
             WHEN subject='Settlement rules' THEN 'A change in the pool can trigger a return before the roll' END AS refund_policy,
        CASE WHEN post_no='1002' THEN 'txid:vout' END AS roll_protocol,
        CASE WHEN starts_with(url,'https://') THEN url
             WHEN url='../outcomes.parquet' THEN '../../outcomes.parquet'
             WHEN url='../../btc-settlement-end-20261215/sweeps.csv' THEN '../../../btc-settlement-end-20261215/sweeps.csv' END AS source,
        concat(source_type,'. ',subject,'. ',
               if(observed_utc IS NULL,concat('Forum display ',posted_or_observed,' by ',author,'. '),''),
               reported_or_observed,if(ends_with(reported_or_observed,'.'),' ','. '),
               coalesce(applicability,''),if(applicability IS NULL OR ends_with(applicability,'.'),' ','. '),
               coalesce(evidence_and_limits,''),if(last_edit IS NULL,'',concat(' Edit recorded as ',last_edit,'.'))) AS note
 FROM entries e LEFT JOIN targets ON e.target=threshold;

-- Retain the remaining stake notices. Overlapping menu transcriptions are already registered by address.
INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'limit_notice' AS component,concat('btc-limit-',post_no) AS rule_id,
        if(source_type='operator','documented','unresolved') AS evidence_status,
        'forum_display' AS time_basis,url AS source,concat('Forum display ',observed_at,' by ',author,'. ',n.note) AS note
 FROM limits n ANTI JOIN notices a USING(url) ANTI JOIN snapshots s USING(url);

-- The roll change and the treatment of repeated outputs were both announced in post 1002.
INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'maximum_check' AS component,'btc-limit-1002' AS rule_id,
        'documented' AS evidence_status,'announced_effective' AS time_basis,
        '2013-01-03 00:00:00' AS valid_from_utc,url AS source,note
 FROM limits WHERE post_no=1002;

INSERT INTO rules BY NAME
 WITH changes AS (
  SELECT sample_role,
         max(last_block) FILTER(return_type IN ('above_principal','other_below')) AS previous,
         min(first_block) FILTER(return_type='principal') AS following
  FROM episodes WHERE episode='minimum_report' GROUP BY ALL
 )
 SELECT 'BTC' AS chain,'minimum_change' AS component,concat('btc-minimum-',sample_role) AS rule_id,
        'inferred' AS evidence_status,concat('wager_',sample_role) AS time_basis,
        '2012-12-02' AS valid_from_utc,'2012-12-02' AS valid_to_utc,previous AS first_height,
        following AS last_height,1000000 AS minimum_stake_sats,'../limits/report_checks.csv' AS source,
        'For stakes of 100000 to 999999 satoshis the last non-principal response on the report day preceded the first full return. The reported new minimum was 1000000.' AS note
 FROM changes;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'game_availability' AS component,
        concat('btc-availability-',sample_role,'-',episode,'-',return_type) AS rule_id,
        'observed' AS evidence_status,concat('wager_',sample_role) AS time_basis,threshold,
        first_block AS first_height,last_block AS last_height,'../limits/report_checks.csv' AS source,
        concat(episode,'. ',payments,' observations classified as ',return_type,
               '. Amounts alone leave the processing time and reason for a return uncertain.') AS note
 FROM episodes CROSS JOIN targets WHERE threshold=64000
 AND episode IN ('three_percent_notice','between_edge_notices','one_point_nine_notice');

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'principal_comparison' AS component,
        concat('btc-principal-',sample_role,'-',band,'-',return_type) AS rule_id,
        'observed' AS evidence_status,concat('wager_',sample_role) AS time_basis,
        first_block AS first_height,last_block AS last_height,'../limits/amounts.csv' AS source,
        concat('Stake band ',band,' satoshis. ',payments,' returns ',
            CASE return_type WHEN 'principal' THEN 'equalled principal.'
                 WHEN 'less_10000' THEN 'equalled principal less 10000 satoshis.'
                 ELSE 'equalled principal less 50000 satoshis.' END,
            ' A refund is one possible explanation.') AS note
 FROM bands WHERE return_type IN ('principal','less_10000','less_50000');
