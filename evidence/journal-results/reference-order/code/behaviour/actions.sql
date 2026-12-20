-- Keep transaction boundaries before computing lags, leads and previous net.
CREATE VIEW ev AS FROM '../ledger/@C@-events.parquet';
CREATE VIEW chosen_order AS FROM '../strategy/@C@-order.parquet';
CREATE TEMP TABLE steps AS SELECT actor,h,pos,
    min(id) AS token,min(bet_vout) AS first_output,
    sum(net) FILTER(executed)::BIGINT AS gain,
    bool_or(executed AND net IS NULL) AS gap,bool_or(executed) AS played,
    bool_and(executed AND b IS NOT NULL) AS complete,
    count(*) AS candidates, min(b) FILTER (executed) AS low_b,
    max(b) FILTER (executed) AS high_b
FROM ev WHERE barrier AND actor IS NOT NULL GROUP BY ALL;
SELECT checked(count(*)=(SELECT count(*) FROM chosen_order) AND
 count(*)=(SELECT count(*) FROM steps),'candidate and ordered transaction keys')
FROM steps JOIN chosen_order USING(actor,h,pos,token);

CREATE TEMP TABLE timeline AS
SELECT actor,h,pos,token,first_output,played,complete,candidates,low_b,high_b,
  row_number() OVER actions AS i,
  if(coalesce(bool_or(gap) OVER earlier,false),NULL,
     coalesce(sum(gain) OVER earlier,0)::BIGINT) AS before_sats,
  coalesce(bool_or(played) OVER later,false) AS continued
FROM steps JOIN chosen_order USING(actor,h,pos,token)
WINDOW actions AS (PARTITION BY actor ORDER BY h,seq),
 earlier AS (actions ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING),
 later AS (actions ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING);
DROP TABLE steps;

CREATE TEMP TABLE actions AS
SELECT t.*,e.multi,e.executed,e.b,e.y,e.bet_vout,e.g,e.era,
       e.executed AND NOT e.multi AND e.y IS NOT NULL AND e.b IS NOT NULL AS prior_ok,
       if(e.executed,e.b,NULL) AS first_b
FROM timeline t JOIN ev e ON t.token=e.id;
SELECT checked(count(*)=(SELECT count(*) FROM timeline)
 AND countif(first_output<>bet_vout OR (NOT multi AND candidates<>1) OR
 (i=1 AND before_sats IS DISTINCT FROM 0) OR first_b<=0 OR (first_b IS NOT NULL AND NOT played))=0,
 'first output or action boundaries') FROM actions;
DROP TABLE timeline;
COPY (SELECT e.id,e.actor,e.txkey,e.bet_vout,e.spend_key,
 CASE WHEN a.continued THEN 'repeat'
      WHEN EXISTS (FROM actions z WHERE z.actor=a.actor AND z.i=2) THEN 'unresolved_followup'
      ELSE 'singleton' END AS cohort
 FROM actions a JOIN ev e ON a.token=e.id
 WHERE a.i=1 AND NOT a.multi AND a.executed AND a.y=1)
 TO '@C@/first-wins.parquet' (COMPRESSION ZSTD);

-- Lag the prior eligibility flag across all candidate actions, including barriers.
CREATE TEMP TABLE adjacent AS
SELECT actor,i,h,token,y,b,before_sats,prior_ok,g,era,continued,
 lag(prior_ok) OVER person AS previous_ok, lag(y) OVER person AS previous_y,
 lead(token) OVER person AS next_token, lead(h) OVER person AS next_h,
 lead(multi) OVER person AS next_multi, lead(first_b) OVER person AS next_b,
 lead(complete) OVER person AS complete, lead(played) OVER person AS next_played,
 lead(low_b) OVER person AS low_b,lead(high_b) OVER person AS high_b
FROM actions
WINDOW person AS (PARTITION BY actor ORDER BY i);
DROP TABLE actions;
COPY (WITH comparisons AS (
 SELECT actor,i,token AS id,y,b,h,before_sats,
   dense_rank() OVER(ORDER BY actor,g,era)::INT AS stratum,
   max(i) FILTER(WHERE i=1 OR NOT previous_ok OR y<>previous_y)
     OVER(PARTITION BY actor ORDER BY i) AS run_start,
   CASE WHEN continued THEN 0 WHEN next_token IS NULL THEN 1 ELSE NULL END AS terminal,
   next_token,next_h,next_multi,next_b,next_played,complete,low_b,high_b,
   (next_b>b)::INT AS raise
 FROM adjacent WHERE prior_ok)
 SELECT * EXCLUDE(run_start),least(3,1+i-run_start)::INT AS pos
 FROM comparisons ORDER BY actor,i) TO '@C@/responses.parquet' (COMPRESSION ZSTD);
DROP TABLE adjacent;
CREATE VIEW responses AS FROM '@C@/responses.parquet';
SELECT checked(count(*)=count(DISTINCT id) AND countif(
 y IS NULL OR b IS NULL OR pos NOT BETWEEN 1 AND 3 OR pos IS NULL OR next_h<h OR
 (next_b IS NULL)<>(raise IS NULL) OR (next_b IS NOT NULL AND terminal IS DISTINCT FROM 0) OR
 (next_played AND terminal IS DISTINCT FROM 0) OR (terminal=1 AND next_token IS NOT NULL) OR
 (raise=1 AND next_b<=b) OR (raise=0 AND next_b>b))=0,
 'inconsistent response, ordering or followup') FROM responses;
