CREATE VIEW facts AS FROM 'history/register/btc-evidence.parquet';
-- Keep wager and settlement clocks distinct. Candidate bits 7, 8 and 9 have equal gross returns.
CREATE VIEW observations AS
 SELECT 'wager' AS time_source,block_height AS height,bet_date AS t,discovery,
        threshold,win_signal,floor_signal FROM facts
 UNION ALL
 SELECT 'spend',spend_height,spend_date,discovery,threshold,win_signal,floor_signal FROM facts;
CREATE MACRO prev_seen(x,k,h) AS last_value(x IGNORE NULLS) OVER
 (PARTITION BY k ORDER BY h ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING);
CREATE MACRO next_seen(x,k,h) AS first_value(x IGNORE NULLS) OVER
 (PARTITION BY k ORDER BY h ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING);
CREATE MACRO evidence_kind(current_vote,prior_vote,next_vote) AS CASE
 WHEN current_vote=0 THEN 'mixed'
 WHEN current_vote IS NOT NULL THEN 'observed'
 WHEN prior_vote IS NULL OR next_vote IS NULL THEN 'open'
 WHEN prior_vote=next_vote AND prior_vote<>0 THEN 'bracketed'
 ELSE 'transition' END;
CREATE MACRO supported(current_vote,prior_vote,next_vote) AS
 CASE WHEN current_vote>0 THEN current_vote
      WHEN current_vote IS NULL AND prior_vote=next_vote AND prior_vote>0 THEN prior_vote END;
CREATE MACRO rate_code(w) AS CASE w
 WHEN 1 THEN 'BTC-1' WHEN 2 THEN 'BTC-2' WHEN 4 THEN 'BTC-3a' WHEN 8 THEN 'BTC-4'
 WHEN 16 THEN 'BTC-5' WHEN 32 THEN 'BTC-6' WHEN 64 THEN 'BTC-7' WHEN 128 THEN 'BTC-8'
 WHEN 256 THEN 'BTC-9' WHEN 448 THEN 'BTC-7/8/9' WHEN 512 THEN 'BTC-10' END;
CREATE MACRO loss_code(d) AS CASE d WHEN 1 THEN 64 WHEN 5430 THEN 128 WHEN 5460 THEN 256 END;
CREATE MACRO family(m) AS CASE WHEN m=448 THEN '7/8/9' ELSE rate_code(m) END;
