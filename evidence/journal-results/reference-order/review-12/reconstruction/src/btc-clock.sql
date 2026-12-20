-- Bracket previously absent heights using the original discovery votes.
-- No vote from the recovered population enters the schedule.
CREATE VIEW u AS FROM 'audit/history/chain/btc-outpoints.parquet';
CREATE TABLE previous AS FROM 'audit/history/register/btc-blocks.parquet';
CREATE TEMP TABLE evidence_by_height AS
WITH requested AS (
 SELECT DISTINCT 'wager' AS time_source,bet_height AS height FROM u WHERE direct
 UNION SELECT DISTINCT 'spend',spend_height FROM u WHERE direct
 UNION SELECT time_source,height FROM previous
)
SELECT r.*,p.w,p.d,p.height IS NOT NULL AS in_register
FROM requested r LEFT JOIN previous p USING (time_source,height);
CREATE TEMP TABLE clocks AS
WITH v AS (
 SELECT *,prev_seen(w,time_source,height) AS prev_win,next_seen(w,time_source,height) AS next_win,
        prev_seen(d,time_source,height) AS prev_floor,next_seen(d,time_source,height) AS next_floor
 FROM evidence_by_height
), m AS (
 SELECT *,evidence_kind(w,prev_win,next_win) AS win_status,
  evidence_kind(d,prev_floor,next_floor) AS minimum_status,
  supported(w,prev_win,next_win) AS gross_mask,supported(d,prev_floor,next_floor) AS loss_floor_evidence
 FROM v
), masks AS (
 SELECT *,if(gross_mask=448,coalesce(loss_code(loss_floor_evidence),448),gross_mask) AS rule_mask FROM m
)
SELECT *,rate_code(rule_mask) AS regime, CASE
 WHEN rule_mask IS NULL THEN win_status WHEN rule_mask=448 THEN 'gross_only'
 WHEN win_status='bracketed' OR (gross_mask=448 AND minimum_status='bracketed') THEN 'bracketed'
 ELSE 'observed' END AS timing_status FROM masks;
SELECT checked(count(*)=(SELECT count(*) FROM previous) AND
 countif((c.rule_mask,c.timing_status) IS DISTINCT FROM (p.rule_mask,p.timing_status))=0,
 'clock projection changed at existing heights') FROM clocks c JOIN previous p USING(time_source,height);
COPY (FROM clocks ORDER BY time_source,height) TO 'history/BTC-clocks.parquet' (COMPRESSION ZSTD);
COPY (SELECT time_source,in_register,timing_status,regime,count(*) heights
 FROM clocks GROUP BY ALL ORDER BY ALL) TO 'qa/BTC-clocks.csv' (HEADER);
