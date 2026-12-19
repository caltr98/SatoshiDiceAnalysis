-- Run from the private reconstruction root. Group only by diagnostic status and payment outcome.
CREATE OR REPLACE TEMP VIEW btc_decisions AS
SELECT status, executed, y, payment_win,
       status IN ('payment_and_roll','payment_only','roll_disagreement') AS played
FROM 'ledger/BTC.parquet';

SELECT CASE WHEN countif(played IS DISTINCT FROM executed)=0
    AND countif(played AND payment_win IS NULL)=0
    AND countif(y IS DISTINCT FROM if(played,payment_win,NULL))=0
    THEN true ELSE error('BTC payment classification mismatch') END FROM btc_decisions;

COPY (SELECT status, payment_win AS won, count(*) AS wagers
      FROM btc_decisions WHERE played GROUP BY ALL ORDER BY status, won)
TO 'BTC-decisions.csv' (HEADER);
