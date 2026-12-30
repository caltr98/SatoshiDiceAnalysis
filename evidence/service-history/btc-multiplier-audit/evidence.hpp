#pragma once

// The archived HTML gives a different edge for the one-in-65536 game.
inline constexpr char catalog[] = R"SQL(
CREATE TEMP TABLE rules AS
WITH html AS (
  SELECT unnest(string_split(content,chr(10))) AS line
  FROM read_text('../paper-orchestra-review-20261214/literature/jan18.raw')
), archive AS (
  SELECT regexp_extract(line,'(1dice[A-Za-z0-9]+)',1) AS address,
         regexp_extract(line,'id="lessthan +([0-9]+)"',1)::BIGINT AS threshold,
         regexp_extract_all(line,'<td align=''right''>([^<]+)<',1) AS cells
  FROM html WHERE contains(line,'id="lessthan')
)
SELECT g.address, g.less_than AS threshold, g.mult::DECIMAL(14,3) AS advertised,
       (advertised*1000)::BIGINT AS published_numerator,
       1000::BIGINT AS published_denominator,
       trim(cells[3],'%')::DECIMAL(8,3) AS archived_edge_percent,
       trim(cells[4],'%')::DECIMAL(8,3) AS archived_return_percent,
       (cells[5]::DECIMAL(28,8)*100000000)::BIGINT AS menu_min_sats,
       (cells[6]::DECIMAL(28,8)*100000000)::BIGINT AS menu_max_sats,
       5*g.less_than + 976*65536 AS model_numerator,
       1000*g.less_than AS model_denominator,
       archived_edge_percent=1.900 AS model_applicable
FROM games g JOIN menu m USING (address) JOIN archive a USING (address)
WHERE g.less_than=m.less_than AND g.less_than=a.threshold AND g.mult=m.mult
  AND advertised=trim(cells[2],'x')::DECIMAL(14,3);

SELECT CASE WHEN count(*)=27 AND count(DISTINCT address)=27 AND sum(model_applicable)=26
            THEN true ELSE error('Inconsistent 27-address menu or edge') END FROM rules;
CREATE MACRO sat(x) AS round(x*100000000)::BIGINT;
)SQL";

// A single payment can have multiple betting outputs. Count those before selecting the
// single-target sample, and count all betting inputs to a spend before attributing it.
inline constexpr char legacy_targets[] = R"SQL(
CREATE TEMP TABLE early_single AS
WITH singles AS (
  SELECT og_txid AS bet_txid, min(out_index) AS bet_vout, min(address) AS dice_address,
         min(next_tx) AS payout_txid, sat(min(amount)) AS stake_sats
  FROM targets GROUP BY og_txid HAVING count(*)=1
)
SELECT s.*, r.date::TIMESTAMP AS bet_date, r.block_height, r.block_pos,
       r.received_from AS archive_sender
FROM singles s LEFT JOIN received r ON r.txid=s.bet_txid
WHERE r.block_height <= 306727 OR r.block_height IS NULL;

CREATE TEMP TABLE input_counts AS
SELECT next_tx AS payout_txid, count(*)::INTEGER AS target_inputs
FROM targets WHERE next_tx IS NOT NULL GROUP BY next_tx HAVING count(*)>1;

CREATE TEMP TABLE responses AS
SELECT txid AS payout_txid, sum(sat(sent_amount)) FILTER (sent_to='(fee)')::BIGINT AS miner_fee_sats,
       count(*) FILTER (sent_to='(fee)') AS fee_rows,
       sum(sat(sent_amount)) FILTER (sent_to<>'(fee)')::BIGINT AS outside_sats,
       count(*) FILTER (sent_to<>'(fee)')::INTEGER AS recipient_outputs
FROM sent GROUP BY txid;
)SQL";

inline constexpr char legacy_payments[] = R"SQL(
CREATE TEMP TABLE history_raw AS
SELECT e.*, CASE WHEN p.payout_txid IS NOT NULL THEN coalesce(outside_sats,0) END AS payout_sats,
       p.miner_fee_sats, p.recipient_outputs,
       CASE WHEN e.payout_txid IS NOT NULL THEN coalesce(i.target_inputs,1) END AS target_inputs,
       e.stake_sats>0 AND e.archive_sender IS NOT NULL AND p.payout_txid IS NOT NULL AS in_source
FROM early_single e LEFT JOIN responses p USING (payout_txid)
LEFT JOIN input_counts i USING (payout_txid);

DROP TABLE early_single;
DROP TABLE responses;
DROP TABLE input_counts;
)SQL";

// The two eras overlap in the address cache. A chain outpoint represents just one payment.
inline constexpr char later_payments[] = R"SQL(
CREATE TEMP TABLE extension_raw AS
SELECT h.payment AS bet_txid,h.idx AS bet_vout,h.address AS dice_address,
       h.spend AS payout_txid,h.stake AS stake_sats,h.dt AS bet_date,h.b AS block_height,
       e.block_pos,e.payout_sats,t.fee AS miner_fee_sats,
       e.payout_output_count AS recipient_outputs,h.nt AS target_inputs,
       h.sb AS settlement_height,h.sdt AS settlement_date,
       coalesce(list_sum(list_transform(h.returned,x->x[2])),0)::BIGINT AS funding_return_sats,
       e.bet_txid IS NOT NULL AS in_source,
       e.bet_txid IS NOT NULL AND (e.bet_date<>h.dt OR e.source_tx_id<>h.id OR
         e.dice_address<>h.address OR e.block_height<>h.b OR e.stake_sats<>h.stake OR
         e.payout_txid IS DISTINCT FROM h.spend) AS wrong_link
FROM closure.history h LEFT JOIN extension e ON h.payment=e.bet_txid AND h.idx=e.bet_vout
LEFT JOIN closure.tx t ON t.id=h.sid WHERE h.n=1;
SELECT CASE WHEN count(*)=85037 AND sum(in_source)=84964 AND NOT bool_or(wrong_link)
            THEN true ELSE error('Later outpoints do not reconcile') END FROM extension_raw;

CREATE TEMP TABLE cross_period AS
SELECT h.bet_txid,h.bet_vout,h.in_source AS historical_source,h.stake_sats=e.stake_sats AS same_stake
FROM history_raw h JOIN extension_raw e USING(bet_txid,bet_vout);
SELECT CASE WHEN count(*) FILTER (historical_source OR NOT same_stake)=0
            THEN true ELSE error('Conflicting outpoint across sources') END FROM cross_period;

CREATE TEMP VIEW combined AS
SELECT h.*,NULL::INTEGER AS settlement_height,NULL::TIMESTAMP AS settlement_date,
       NULL::BIGINT AS funding_return_sats,'historical' AS period
FROM history_raw h ANTI JOIN cross_period c USING (bet_txid,bet_vout)
UNION ALL BY NAME
SELECT * EXCLUDE(wrong_link),'extension' AS period FROM extension_raw;
)SQL";

inline constexpr char prior_labels[] = R"SQL(
CREATE TEMP VIEW previous AS
SELECT bet_txid,bet_vout,block_height AS old_height,bet_date AS old_date,
       dice_address AS old_address,stake_sats AS old_stake,payout_sats AS old_return,
       payout_txid AS old_spend,wallet_id,blockchain_win::INTEGER AS old_win,
       outcome_resolution_status AS old_rule,NULL::VARCHAR AS old_exclusion
FROM accepted
UNION ALL BY NAME
SELECT bet_txid,bet_vout,bet_date AS old_date,dice_address AS old_address,exclusion_reason AS old_exclusion
FROM rejected;

CREATE TEMP TABLE joined_payments AS
SELECT c.*, p.wallet_id,p.old_win,p.old_rule,p.old_exclusion,
       CASE WHEN old_win=1 THEN 'win' WHEN old_win=0 THEN 'loss'
            WHEN old_exclusion IS NOT NULL THEN old_exclusion ELSE 'outside_source' END AS original,
       c.in_source<>(p.bet_txid IS NOT NULL)
       OR (p.bet_txid IS NOT NULL AND (p.old_address<>c.dice_address OR p.old_date<>c.bet_date))
       OR (p.old_win IS NOT NULL AND (p.old_height<>c.block_height OR
           p.old_stake IS DISTINCT FROM c.stake_sats OR p.old_return IS DISTINCT FROM c.payout_sats
           OR p.old_spend IS DISTINCT FROM c.payout_txid)) AS original_conflict
FROM combined c LEFT JOIN previous p USING (bet_txid,bet_vout);
DROP VIEW combined;
DROP TABLE history_raw;
DROP TABLE extension_raw;

SELECT CASE WHEN count(*) FILTER (original_conflict)=0 AND sum(in_source)=4829637
  AND count(old_win)=4798048 AND count(old_exclusion)=31589 AND sum(old_win)=2167734
  THEN true ELSE error('Previous ledger and candidate reconciliation failed') END FROM joined_payments;
)SQL";
