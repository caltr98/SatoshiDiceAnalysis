CREATE VIEW main_report AS FROM 'BCH/responses.parquet';
CREATE VIEW alternative AS FROM 'BCH-unresolved/responses.parquet';
COPY (SELECT coalesce(a.y,b.y) AS y,count(a.id) AS original_n,count(b.id) AS alternative_n,
 countif(b.id IS NULL) AS removed,countif(a.id IS NULL) AS added,
 countif(a.terminal IS DISTINCT FROM b.terminal) AS changed_followup,
 countif(a.next_token IS DISTINCT FROM b.next_token) AS changed_successor,
 countif(a.raise IS DISTINCT FROM b.raise) AS changed_answer,
 countif(a.pos IS DISTINCT FROM b.pos) AS changed_run_position,
 countif(a.before_sats IS DISTINCT FROM b.before_sats) AS changed_net,
 countif(a.raise IS NOT NULL AND a.before_sats IS NULL AND b.before_sats IS NOT NULL) AS added_adjusted,
 countif(a.raise IS NOT NULL AND b.before_sats IS NULL AND a.before_sats IS NOT NULL) AS lost_adjusted
 FROM main_report a FULL JOIN alternative b USING(id)
 GROUP BY ALL ORDER BY y) TO 'BCH-sensitivity.csv' (HEADER);
SELECT checked(count(*)=2 AND
 sum(added_adjusted-lost_adjusted)=(SELECT n FROM 'BCH-unresolved/model_support.csv')-
 (SELECT n FROM 'BCH/model_support.csv'),'same support changes as model') FROM 'BCH-sensitivity.csv';
