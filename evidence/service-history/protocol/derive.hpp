#pragma once

inline constexpr char source[] = R"SQL(
CREATE MACRO checked(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
CREATE VIEW bets AS FROM 'outcomes.parquet';
CREATE TABLE disclosures AS
SELECT date AS day, secret_key, nullif(position_key,'') AS positions
FROM read_csv('../../keys.csv',header=true,auto_detect=false,null_padding=true,nullstr='NULL',
              columns={'date':'DATE','secret_key':'VARCHAR','position_key':'VARCHAR'});

CREATE TABLE register AS
WITH lines AS (
  SELECT unnest(string_split(content,chr(10))) AS line
  FROM read_text('../../SatoshiDiceAnalysis/evidence/satoshidice/historical-service-2014-2017/raw/official-daily-secret-hash-2014-10-14.txt')
), records AS (
  SELECT regexp_split_to_array(trim(line),'\s+') AS fields FROM lines
  WHERE trim(line)<>'' AND NOT contains(line,'HMAC Hashes')
), commits AS (
  SELECT replace(fields[1],'.','-')::DATE AS day, fields[2] AS commitment, fields[3] AS position_hash
  FROM records
)
SELECT day,commitment,position_hash,secret_key,sha256(secret_key)=commitment AS verified
FROM commits FULL JOIN disclosures USING(day);

SELECT checked(count(*)=794 AND count(DISTINCT day)=794 AND count(DISTINCT secret_key)=793
  AND count(positions)=0 AND count(*) FILTER(WHERE day='2014-06-04' AND secret_key IS NULL)=1
  AND bool_and(regexp_full_match(secret_key,'[a-zA-Z0-9]{64}')), 'Invalid disclosures')
FROM disclosures;
SELECT checked(count(*)=886 AND count(DISTINCT day)=886 AND count(commitment)=886
  AND min(day)='2012-04-17' AND max(day)='2014-09-19' AND countif(verified)=793
  AND bool_and(regexp_full_match(commitment,'[a-f0-9]{64}'))
  AND bool_and(regexp_full_match(position_hash,'[a-f0-9]{64}'))
  AND bool_and((position_hash IS NOT NULL)=(day>='2014-06-20')), 'Invalid commitment ledger')
FROM register;

CREATE VIEW keys AS SELECT day,secret_key FROM register WHERE verified AND position_hash IS NULL;
CREATE MACRO scheme(d) AS CASE WHEN d<'2013-01-03' THEN 'txid'
    WHEN d<'2014-06-20' THEN 'txid:vout' WHEN d IS NOT NULL THEN 'positions_period' ELSE 'unknown' END;
CREATE MACRO choose_roll(d,x,y) AS CASE scheme(d) WHEN 'txid' THEN x WHEN 'txid:vout' THEN y END;
CREATE MACRO status_at(t,w,p) AS CASE WHEN t IS NULL THEN 'missing_time'
    WHEN w IS NULL THEN 'no_secret' WHEN hour(t)<>0 THEN 'block_day'
    WHEN p IS NULL THEN 'previous_missing' WHEN p<>w THEN 'days_disagree' ELSE 'days_agree' END;
CREATE MACRO reference_at(t,w,p) AS CASE WHEN status_at(t,w,p) IN ('block_day','days_agree') THEN w END;
)SQL";

inline constexpr char derive[] = R"SQL(
CREATE VIEW inputs AS
SELECT bet_txid, bet_vout, bet_date, threshold, dice_address, eligibility,
       CASE WHEN right(bet_txid,1) IN ('0','2','4','6','8','a','c','e') THEN 'even' ELSE 'odd' END AS split,
       bet_date::DATE AS day, scheme(day) AS protocol, bet_txid||':'||bet_vout::VARCHAR AS indexed_message
FROM bets;

CREATE VIEW numbers AS
SELECT i.* EXCLUDE(indexed_message),
       classic_roll(coalesce(k.secret_key,''),bet_txid) AS txid_roll,
       classic_roll(coalesce(k.secret_key,''),indexed_message) AS indexed_roll,
       classic_roll(coalesce(p.secret_key,''),bet_txid) AS previous_txid_roll,
       classic_roll(coalesce(p.secret_key,''),indexed_message) AS previous_indexed_roll
FROM inputs i LEFT JOIN keys k ON i.day=k.day LEFT JOIN keys p ON i.day-1=p.day;

CREATE VIEW results AS
SELECT *, choose_roll(day,txid_roll,indexed_roll) AS block_day_roll,
       choose_roll(day-1,previous_txid_roll,previous_indexed_roll) AS previous_day_roll,
       block_day_roll<threshold AS block_day_win, previous_day_roll<threshold AS previous_day_win,
       status_at(bet_date,block_day_win,previous_day_win) AS roll_status,
       reference_at(bet_date,block_day_win,previous_day_win) AS independent_win,
       reference_at(bet_date,txid_roll<threshold,previous_txid_roll<threshold) AS hash_only_win,
       reference_at(bet_date,indexed_roll<threshold,previous_indexed_roll<threshold) AS indexed_win
FROM numbers;
)SQL";

inline constexpr char save[] = R"SQL(
COPY (SELECT day,commitment,position_hash,secret_key IS NOT NULL AS disclosed,verified
      FROM register ORDER BY day) TO 'history/protocol/commitments.csv' (HEADER);
COPY results TO 'history/protocol/rolls.parquet' (FORMAT PARQUET);
)SQL";
