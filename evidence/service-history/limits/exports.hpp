#pragma once
inline constexpr char limit_aggregate[] = R"SQL(
CREATE TABLE daily AS
SELECT bet_day,dice_address,threshold,band,sample_role,return_type,
       count(*) AS payments,min(stake_sats) AS min_sent,max(stake_sats) AS max_sent,
       min(block_height) AS first_block,max(block_height) AS last_block,
       count(settlement_height) AS known_spend_heights,
       min(settlement_height) AS first_spend_block,max(settlement_height) AS last_spend_block
FROM payments GROUP BY ALL;

CREATE TABLE comparisons AS
SELECT p.bet_txid,p.bet_vout,p.dice_address,p.threshold,s.observed_at,s.source_type,s.url,
       p.sample_role,p.return_type,p.stake_sats,s.min_sats,s.max_sats,
       CASE WHEN s.max_sats<0 THEN 'invalid_display'
            WHEN p.stake_sats>s.max_sats THEN 'above'
            WHEN p.stake_sats<s.min_sats THEN 'below'
            WHEN s.min_sats IS NULL THEN 'within_max_only'
            ELSE 'within' END AS comparison
FROM payments p JOIN snapshots s ON p.dice_address=s.dice_address AND p.bet_day=s.observed_at::DATE;

CREATE TABLE mentions AS
SELECT post_no,observed_at,url,regexp_extract(body,'[a-f0-9]{64}') AS txid
FROM citations WHERE post_no IN (526,1190,4119);

CREATE VIEW cases AS
SELECT m.*,p.* FROM mentions m LEFT JOIN payments p ON m.txid=p.bet_txid OR m.txid=p.payout_txid;

CREATE VIEW flagged AS
SELECT p.*,coalesce(x.outside_snapshot,false) AS outside_snapshot,
       coalesce(x.invalid_display,false) AS invalid_display
FROM payments p LEFT JOIN (
    SELECT bet_txid,bet_vout,bool_or(comparison IN ('above','below')) AS outside_snapshot,
           bool_or(comparison='invalid_display') AS invalid_display
    FROM comparisons GROUP BY ALL
) x USING(bet_txid,bet_vout)
WHERE stake_sats<1000000 OR x.outside_snapshot OR x.invalid_display OR principal_candidates>0
   OR return_type IN ('principal','less_10000','less_50000','unattributed');

CREATE VIEW changes AS
SELECT n.post_no,n.observed_at::DATE AS report_day,n.subject,d.dice_address,d.threshold,
       d.band,d.sample_role,d.return_type,
       CASE WHEN d.bet_day<report_day THEN 'before'
            WHEN d.bet_day=report_day THEN 'same_day' ELSE 'after' END AS timing,
       sum(d.payments) AS payments,min(d.bet_day) AS first_day,max(d.bet_day) AS last_day,
       min(d.first_block) AS first_block,max(d.last_block) AS last_block,
       sum(d.known_spend_heights) AS known_spend_heights,
       min(d.first_spend_block) AS first_spend_block,max(d.last_spend_block) AS last_spend_block
FROM daily d JOIN notices n ON
     (n.post_no IN (419,468,499,534) AND d.threshold=64000)
  OR (n.post_no IN (879,887,1190,1701,1736,1755) AND d.band<>'at_least_1000000')
  OR (n.post_no=1795 AND 100*d.threshold<65536)
  OR n.post_no IN (3554,3876,4125)
WHERE d.bet_day IS NOT NULL GROUP BY ALL;
)SQL";

inline constexpr char limit_exports[] = R"SQL(
COPY (FROM snapshots ORDER BY observed_at,threshold) TO 'history/limits/snapshots.csv' (HEADER);
COPY (FROM notices ORDER BY observed_at,threshold) TO 'history/limits/notices.csv' (HEADER);
COPY (FROM addresses_mentioned ORDER BY threshold) TO 'history/limits/player_list.csv' (HEADER);
COPY (FROM daily ORDER BY bet_day,threshold,band,sample_role,return_type) TO 'history/limits/by_day.csv' (HEADER);
COPY (SELECT dice_address,threshold,band,sample_role,return_type,
             sum(payments) AS payments,min(min_sent) AS min_sent,max(max_sent) AS max_sent,
             min(bet_day) AS first_day,max(bet_day) AS last_day,
             min(first_block) AS first_block,max(last_block) AS last_block,
             sum(known_spend_heights) AS known_spend_heights,
             min(first_spend_block) AS first_spend_block,max(last_spend_block) AS last_spend_block
      FROM daily GROUP BY ALL ORDER BY threshold,band,sample_role,return_type)
TO 'history/limits/by_address.csv' (HEADER);
COPY (SELECT period,dice_address,threshold,band,sample_role,disposition,eligibility,
             count(*) AS payments,count(*) FILTER(target_inputs>1) AS multiple_target_inputs,
             count(*) FILTER(recipient_outputs>1) AS multiple_recipient_outputs,
             count(*) FILTER(principal_candidates>0) AS separate_principal_candidates,
             count(*) FILTER(swept) AS swept,count(*) FILTER(bet_day IS NULL) AS missing_day,
             count(*) FILTER(block_height IS NULL) AS missing_height,
             count(*) FILTER(payout_sats IS NULL) AS missing_return_value,
             count(*) FILTER(settlement_height IS NOT NULL) AS known_spend_heights
      FROM payments GROUP BY ALL ORDER BY period,threshold,band,sample_role,disposition,eligibility)
TO 'history/limits/coverage.csv' (HEADER);
COPY (SELECT observed_at,source_type,threshold,dice_address,min_sats,max_sats,sample_role,
             comparison,return_type,count(*) AS payments,min(stake_sats) AS min_sent,max(stake_sats) AS max_sent,url
      FROM comparisons GROUP BY ALL ORDER BY observed_at,threshold,sample_role,comparison,return_type)
TO 'history/limits/snapshot_checks.csv' (HEADER);
COPY (FROM changes ORDER BY post_no,threshold,band,sample_role,return_type,first_day)
TO 'history/limits/transitions.csv' (HEADER);
COPY (FROM cases ORDER BY post_no,bet_txid,bet_vout) TO 'history/limits/cited_payments.csv' (HEADER);
COPY flagged TO 'history/limits/exceptions.parquet' (FORMAT PARQUET);
)SQL";

inline constexpr char limit_verification[] = R"SQL(
SELECT CASE WHEN sum(payments)=12697 AND sum(payments) FILTER(comparison<>'within')=37
            AND sum(payments) FILTER(return_type<>'unattributed')=12690
            AND sum(payments) FILTER(return_type<>'unattributed' AND comparison<>'within')=30
       THEN true ELSE error('Counts differ from January snapshot audit') END
FROM 'history/limits/snapshot_checks.csv' WHERE source_type='archived_menu';
SELECT CASE WHEN (SELECT sum(payments) FROM 'history/limits/by_address.csv')=4830565
             AND (SELECT sum(payments) FROM 'history/limits/by_day.csv')=4830565
             AND (SELECT sum(payments) FROM 'history/limits/coverage.csv')=4830565
             AND (SELECT count(*) FROM 'history/limits/snapshots.csv')=37
             AND (SELECT count(*) FROM 'history/limits/exceptions.parquet' WHERE return_type='unattributed')=1953
             AND (SELECT count(*) FROM 'history/limits/exceptions.parquet')=(SELECT count(*) FROM flagged)
       THEN true ELSE error('Export reconciliation failed') END;
SELECT sample_role,band,return_type,sum(payments) AS payments FROM daily
GROUP BY ALL ORDER BY sample_role,band,return_type;
)SQL";
