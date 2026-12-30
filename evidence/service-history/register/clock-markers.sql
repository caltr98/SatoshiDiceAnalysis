-- One class can reappear. Report all runs in the sequence of informative observations.
CREATE TEMP TABLE signals AS
 SELECT time_source,height,t,threshold,discovery,'winning_payment' AS component,
        rate_code(win_signal) AS signal FROM observations WHERE win_signal IS NOT NULL
 UNION ALL
 SELECT time_source,height,t,threshold,discovery,'loss_payment',
        if(floor_signal=1,'below 5430',floor_signal::VARCHAR) FROM observations WHERE floor_signal IS NOT NULL;

COPY (
 SELECT time_source,threshold,discovery,component,signal,count(*) AS evidence,
        min(height) AS first_height,max(height) AS last_height,
        arg_min(t,height) AS first_at_height,arg_max(t,height) AS last_at_height
 FROM signals GROUP BY GROUPING SETS ((time_source,threshold,discovery,component,signal),
                                        (time_source,discovery,component,signal))
 ORDER BY time_source,threshold NULLS FIRST,component,discovery DESC,first_height
) TO 'history/register/btc-markers.csv' (HEADER);

CREATE TEMP VIEW mixtures AS
 SELECT time_source,height,t,discovery,component,signal,count(*) AS n FROM signals GROUP BY ALL;
CREATE TEMP VIEW identified AS
 SELECT time_source,height,t,discovery,component,string_agg(signal,', ' ORDER BY signal) AS states,
    sum(n) AS witnesses FROM mixtures GROUP BY ALL;
CREATE TEMP TABLE runs AS
 WITH flags AS (SELECT *,states IS DISTINCT FROM lag(states) OVER
    (PARTITION BY time_source,component,discovery ORDER BY height) AS changed FROM identified)
 SELECT *,sum(changed::INT) OVER(PARTITION BY time_source,component,discovery ORDER BY height) AS run_no
 FROM flags;
COPY (
 SELECT time_source,component,discovery,run_no,states,count(*) AS observed_blocks,sum(witnesses) AS observations,
        min(height) AS first_height,max(height) AS last_height,
        arg_min(t,height) AS first_at_height,arg_max(t,height) AS last_at_height
 FROM runs GROUP BY ALL ORDER BY time_source,component,discovery DESC,run_no
) TO 'history/register/btc-runs.csv' (HEADER);

COPY (
 SELECT time_source,component,height,t,discovery,signal,n FROM mixtures
 WHERE (time_source,component,discovery,height) IN
   (SELECT time_source,component,discovery,height FROM mixtures GROUP BY ALL HAVING count(*)>1)
 ORDER BY time_source,component,height,discovery DESC,signal
) TO 'history/register/btc-mixed.csv' (HEADER);

COPY (
 SELECT time_source,threshold,component,discovery,t::DATE AS evidence_date,signal,count(*) AS observations,
    min(height) AS first_height,max(height) AS last_height
 FROM signals GROUP BY ALL ORDER BY time_source,threshold,evidence_date,discovery DESC,component,signal
) TO 'history/register/btc-daily.csv' (HEADER);
