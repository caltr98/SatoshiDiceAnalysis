-- Reproduce the archived 2014-2017 SatoshiDice service-extension findings.
-- Run from the SatoshiDiceAnalysis repository root with DuckDB.

WITH candidate_years AS (
    SELECT
        year(bet_date) AS wager_year,
        count(*) AS candidates
    FROM read_parquet(
        'evidence/combined-analysis/btc-service-extension-wager-candidates.parquet'
    )
    GROUP BY 1
),
event_years AS (
    SELECT
        year(bet_date) AS wager_year,
        count(*) AS settlement_resolved_events
    FROM read_parquet(
        'evidence/combined-analysis/btc-service-extension-wager-events.parquet'
    )
    GROUP BY 1
)
SELECT
    candidate_years.wager_year,
    candidates,
    coalesce(settlement_resolved_events, 0) AS settlement_resolved_events
FROM candidate_years
LEFT JOIN event_years USING (wager_year)
ORDER BY wager_year;

SELECT
    year(bet_date) AS wager_year,
    legacy_status,
    count(*) AS candidate_count
FROM read_parquet(
    'evidence/combined-analysis/btc-service-extension-wager-candidates.parquet'
)
GROUP BY 1, 2
ORDER BY 1, 2;

SELECT
    strftime(bet_date, '%Y-%m') AS wager_month,
    count(*) AS settlement_resolved_events
FROM read_parquet(
    'evidence/combined-analysis/btc-service-extension-wager-events.parquet'
)
WHERE year(bet_date) IN (2015, 2016)
GROUP BY 1
ORDER BY 1;

-- These are target candidates, not accepted/resolved wagers.
SELECT
    bet_date,
    bet_txid,
    legacy_status
FROM read_parquet(
    'evidence/combined-analysis/btc-service-extension-wager-candidates.parquet'
)
WHERE bet_date >= TIMESTAMP '2017-08-01'
ORDER BY bet_date;

SELECT
    min(bet_date) AS first_analysis_ready_bch_wager,
    max(bet_date) AS last_analysis_ready_bch_wager,
    count(*) AS analysis_ready_bch_wagers
FROM read_parquet(
    'evidence/combined-analysis/bch-legacy-wager-events.parquet'
);
