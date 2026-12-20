-- All voting columns use discovery rows only. Blocks without even-hash signals still have a row.
CREATE TEMP TABLE evidence_by_height AS
 SELECT time_source,height,min(t) AS block_utc,max(t) AS latest_utc,count(*) AS payments,
  countif(discovery) AS discovery_payments,
  count(win_signal) FILTER(discovery) AS identifying_wins,
  count(floor_signal) FILTER(discovery) AS identifying_losses,
  CASE WHEN min(win_signal) FILTER(discovery)=max(win_signal) FILTER(discovery) THEN min(win_signal) FILTER(discovery)
       WHEN count(win_signal) FILTER(discovery)>0 THEN 0 END AS w,
  CASE WHEN min(floor_signal) FILTER(discovery)=max(floor_signal) FILTER(discovery) THEN min(floor_signal) FILTER(discovery)
       WHEN count(floor_signal) FILTER(discovery)>0 THEN 0 END AS d
 FROM observations GROUP BY time_source,height;

SELECT checked(countif(height IS NULL OR block_utc IS NULL OR block_utc<>latest_utc)=0
  AND sum(payments)=2*4828612 AND sum(discovery_payments)=2*2414517,
  'clock coverage or divergent timestamps') FROM evidence_by_height;

COPY (
 WITH neighbors AS (
   SELECT * EXCLUDE(latest_utc),prev_seen(w,time_source,height) AS prev_win,next_seen(w,time_source,height) AS next_win,
          prev_seen(d,time_source,height) AS prev_floor,next_seen(d,time_source,height) AS next_floor,
          prev_seen(if(w IS NOT NULL,height,NULL),time_source,height) AS prev_w_height,
          next_seen(if(w IS NOT NULL,height,NULL),time_source,height) AS next_w_height,
          prev_seen(if(d IS NOT NULL,height,NULL),time_source,height) AS prev_d_height,
          next_seen(if(d IS NOT NULL,height,NULL),time_source,height) AS next_d_height
   FROM evidence_by_height
 ), resolved AS (
   SELECT *,evidence_kind(w,prev_win,next_win) AS win_status,
            evidence_kind(d,prev_floor,next_floor) AS minimum_status,
            supported(w,prev_win,next_win) AS gross_mask,
            supported(d,prev_floor,next_floor) AS loss_floor_evidence
   FROM neighbors
 ), combined AS (
   SELECT *,CASE WHEN gross_mask=448 THEN coalesce(loss_code(loss_floor_evidence),448) ELSE gross_mask END AS rule_mask
   FROM resolved
 )
 SELECT *,rate_code(rule_mask) AS regime,
   CASE WHEN rule_mask IS NULL THEN win_status
        WHEN rule_mask=448 THEN 'gross_only'
        WHEN win_status='bracketed' OR (gross_mask=448 AND minimum_status='bracketed') THEN 'bracketed'
        ELSE 'observed' END AS timing_status
 FROM combined ORDER BY time_source,height
) TO 'history/register/btc-blocks.parquet' (FORMAT PARQUET);

COPY (
 SELECT time_source,regime,timing_status,count(*) AS blocks,sum(payments) AS payments,
    sum(payments-discovery_payments) AS check_payments,min(height) AS first_height,max(height) AS last_height,
    arg_min(block_utc,height) AS first_at_height,arg_max(block_utc,height) AS last_at_height,
    sum(identifying_wins) AS discovery_wins,sum(identifying_losses) AS discovery_floor_observations
 FROM 'history/register/btc-blocks.parquet'
 GROUP BY ALL ORDER BY time_source,first_height,timing_status
) TO 'history/register/btc-clock-coverage.csv' (HEADER);

COPY (
 FROM 'history/register/btc-blocks.parquet' WHERE timing_status IN ('mixed','transition')
 OR (gross_mask=448 AND minimum_status IN ('mixed','transition'))
 ORDER BY time_source,height
) TO 'history/register/btc-boundary-blocks.csv' (HEADER);
