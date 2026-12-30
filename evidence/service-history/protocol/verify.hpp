#pragma once

inline constexpr char preflight[] = R"SQL(
SELECT checked(count(*)=4830565 AND count(DISTINCT dice_address)=27
  AND count(bet_txid)=count(*) AND count(bet_vout)=count(*) AND count(threshold)=count(*)
  AND min(bet_vout)>=0 AND bool_and(regexp_full_match(bet_txid,'[a-f0-9]{64}'))
  AND min(threshold)>0 AND max(threshold)<=65536 AND count(bet_date)=4830564,
  'Unexpected outpoint, threshold or block timestamp') FROM bets;
)SQL";

inline constexpr char saved[] = R"SQL(
CREATE VIEW rolls AS FROM 'history/protocol/rolls.parquet';
CREATE VIEW keyed AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/btc_candidates_hmac.parquet';
CREATE VIEW days AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/btc_candidates_two_day.parquet';
)SQL";

inline constexpr char counts[] = R"SQL(
SELECT checked(count(*)=4830565 AND count(DISTINCT (bet_txid, bet_vout))=count(*)
  AND countif(eligibility='eligible')=4828612
  AND countif(eligibility='eligible' AND independent_win IS NOT NULL)=4672653+3
  AND countif(eligibility='eligible' AND roll_status='days_disagree')=71169
  AND countif(eligibility='eligible' AND roll_status='previous_missing')=10
  AND countif(eligibility='eligible' AND roll_status='no_secret')=84780-3
  AND countif(independent_win IS NOT NULL AND hour(bet_date)=0
      AND previous_day_win IS DISTINCT FROM independent_win)=0
  AND countif((block_day_roll IS NULL) IS DISTINCT FROM (day IS NULL OR day='2014-06-04'
      OR day>'2014-06-19'))=0, 'Coverage differs from reported BTC audit') FROM rolls;
CREATE VIEW paired AS
SELECT b.bet_txid,b.bet_vout,b.bet_date,b.block_height,b.period,b.eligibility,b.roll_status AS cached_status,
       b.independent_win::BOOLEAN AS cached_win,r.block_day_roll,r.independent_win,r.threshold,r.dice_address,
       b.block_day_win IS NULL AND r.block_day_win IS NOT NULL AS added,
       (
   r.bet_date IS DISTINCT FROM b.bet_date OR r.dice_address<>b.dice_address OR r.threshold<>b.threshold
   OR (b.block_day_win IS NOT NULL AND b.block_day_win::BOOLEAN IS DISTINCT FROM r.block_day_win)
   OR (b.block_day_win IS NOT NULL AND b.previous_day_win::BOOLEAN IS DISTINCT FROM r.previous_day_win)
   OR (b.block_day_win IS NOT NULL AND b.independent_win::BOOLEAN IS DISTINCT FROM r.independent_win)
   ) AS mismatch
FROM rolls r JOIN bets b USING(bet_txid,bet_vout);

SELECT checked(count(*)=4830565 AND countif(mismatch)=0
  AND countif(eligibility='eligible' AND cached_win IS NOT NULL)=4672653
  AND countif(eligibility='eligible' AND cached_status='no_secret')=84780
  AND countif(eligibility='eligible' AND added)=3
  AND countif(eligibility='eligible' AND added AND block_height=306729
              AND bet_date='2014-06-19 23:57:06' AND independent_win IS NOT NULL)=3,
  'Mismatch in recorded evidence') FROM paired;
COPY (SELECT * EXCLUDE(mismatch) FROM paired WHERE added ORDER BY bet_date,bet_txid,bet_vout)
  TO 'history/protocol/uncached.csv' (HEADER);
)SQL";

inline constexpr char caches[] = R"SQL(
SELECT checked(count(*)=(SELECT count(*) FROM keyed) AND countif(
  r.bet_txid IS NULL OR r.bet_date<>c.date::TIMESTAMP OR r.threshold<>c.less_than
  OR r.dice_address<>c.address OR c.hmac_win::BOOLEAN IS DISTINCT FROM r.block_day_win)=0,
  'Cached HMAC result disagrees') FROM keyed c LEFT JOIN rolls r
  ON c.og_txid=r.bet_txid AND c.out_index=r.bet_vout;
SELECT checked(count(*)=(SELECT count(*) FROM days) AND countif(
  r.bet_txid IS NULL OR r.bet_date<>c.date::TIMESTAMP OR r.threshold<>c.less_than
  OR r.dice_address<>c.address OR c.hmac_win::BOOLEAN IS DISTINCT FROM r.block_day_win
  OR nullif(c.prev_win,-1)::BOOLEAN IS DISTINCT FROM r.previous_day_win)=0,
  'Cached day results disagree') FROM days c LEFT JOIN rolls r
  ON c.og_txid=r.bet_txid AND c.out_index=r.bet_vout;
)SQL";

inline constexpr char reports[] = R"SQL(
COPY (SELECT eligibility,protocol,split,roll_status,count(*) AS outpoints,
  count(block_day_roll) AS rolls,count(independent_win) AS resolved,
  countif(independent_win) AS wins,countif(NOT independent_win) AS losses
  FROM rolls GROUP BY ALL ORDER BY ALL) TO 'history/protocol/coverage.csv' (HEADER);

COPY (SELECT day,protocol,split,eligibility,count(*) AS outpoints,count(independent_win) AS resolved,
  countif(independent_win) AS wins,countif(NOT independent_win) AS losses,
  countif(hash_only_win IS NOT NULL AND indexed_win IS NOT NULL) AS comparable,
  countif(hash_only_win<>indexed_win) AS distinguishing,
  countif(hash_only_win AND NOT indexed_win) AS hash_only_wins,
  countif(indexed_win AND NOT hash_only_win) AS indexed_only_wins,
  countif(roll_status='days_disagree') AS day_conflicts,
  countif(roll_status='previous_missing') AS previous_missing
  FROM rolls GROUP BY ALL ORDER BY ALL) TO 'history/protocol/daily.csv' (HEADER);

COPY (SELECT dice_address,threshold,protocol,split,eligibility,count(*) AS outpoints,
  count(independent_win) AS resolved,countif(independent_win) AS wins,
  countif(NOT independent_win) AS losses,countif(hash_only_win<>indexed_win) AS distinguishing
  FROM rolls GROUP BY ALL ORDER BY ALL) TO 'history/protocol/by-address.csv' (HEADER);
)SQL";

inline void verify(Database& db) {
    db.run(saved);
    db.run(counts);
    db.run(caches);
    db.run(reports);
    db.show("SELECT (SELECT count(*) FROM days) AS cached, count(*) AS outpoints, count(independent_win) AS resolved FROM rolls");
}
