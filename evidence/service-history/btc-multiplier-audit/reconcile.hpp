#pragma once
#include "database.hpp"
#include "evidence.hpp"

inline constexpr char key_checks[] = R"SQL(
SELECT CASE WHEN count(*)=count(DISTINCT (bet_txid,bet_vout)) AND
         count(*) FILTER(WHERE length(bet_txid)<>64 OR bet_vout<0 OR bet_txid IS NULL
          OR bet_vout IS NULL OR stake_sats IS NULL OR stake_sats<0 OR
          payout_sats<0 OR stake_sats>9223372036854775807//64000000)=0
       THEN true ELSE error('Invalid outpoint, duplicate or unsafe satoshi range') END
FROM joined_payments;
SELECT CASE WHEN count(*)=count(DISTINCT (og_txid,out_index)) AND count(*)=count(hmac_win)
       AND count(*)=(SELECT count(*) FROM keyed) AND min(hmac_win)=0 AND max(hmac_win)=1
       THEN true ELSE error('Unusable cached roll keys') END FROM days;
SELECT CASE WHEN count(*)=(SELECT count(*) FROM keyed)
       THEN true ELSE error('Roll cache differs between datasets') END
FROM keyed JOIN days USING(og_txid,out_index,address,less_than,hmac_win,date);
)SQL";

inline constexpr char attach_evidence[] = R"SQL(
CREATE TEMP VIEW independent_days AS
SELECT og_txid AS bet_txid,out_index AS bet_vout,address AS roll_address,
       date::TIMESTAMP AS roll_date,less_than AS roll_threshold,
       hmac_win::INTEGER AS block_day_win, nullif(prev_win,-1)::INTEGER AS previous_day_win
FROM days;
CREATE TEMP VIEW transfers AS
SELECT payment AS bet_txid, count(*) AS separate_candidates,
       count(*) FILTER (amount=stake) AS principal_candidates,
       string_agg(later_tx,',' ORDER BY rdate,later_tx) AS possible_separate_txids
FROM separate GROUP BY payment;
CREATE TEMP VIEW enriched AS
SELECT p.* EXCLUDE(original_conflict,archive_sender),r.threshold,r.published_numerator,r.model_applicable,
       (s.spend IS NOT NULL) AS swept,coalesce(l.b>414702,p.block_height>414702) AS after_endpoint,
       coalesce(x.separate_candidates,0) AS separate_candidates,
       coalesce(x.principal_candidates,0) AS principal_candidates,x.possible_separate_txids,
       d.block_day_win,d.previous_day_win,
       d.bet_txid IS NOT NULL AND (d.roll_address<>p.dice_address OR d.roll_date<>p.bet_date
                                    OR d.roll_threshold<>r.threshold) AS roll_conflict,
       CASE WHEN d.block_day_win IS NULL THEN 'no_secret'
            WHEN hour(p.bet_date)<>0 THEN 'block_day'
            WHEN d.previous_day_win IS NULL THEN 'previous_missing'
            WHEN d.previous_day_win<>d.block_day_win THEN 'days_disagree'
            ELSE 'days_agree' END AS roll_status,
       CASE WHEN roll_status IN ('block_day','days_agree') THEN d.block_day_win END AS independent_win,
       CASE WHEN p.bet_date::DATE=DATE '2013-01-18'
            THEN p.stake_sats BETWEEN r.menu_min_sats AND r.menu_max_sats END AS in_menu_limits,
       CASE WHEN p.stake_sats>0 AND p.payout_sats IS NOT NULL THEN
          (abs(p.payout_sats-p.stake_sats)*2000<p.stake_sats OR p.payout_sats=p.stake_sats-10000)
            END AS old_refund_test,
       CASE WHEN p.in_source AND p.payout_sats IS NOT NULL
            THEN (2*p.payout_sats>p.stake_sats)::INTEGER END AS half_stake_win,
       CASE WHEN s.spend IS NOT NULL THEN 'consolidation'
            WHEN p.period='extension' AND p.payout_txid IS NULL THEN 'unspent'
            WHEN p.payout_txid IS NULL THEN 'no_archived_spend'
            WHEN p.target_inputs>1 THEN 'shared_spend'
            WHEN p.payout_sats IS NULL THEN 'unknown_return'
            WHEN p.payout_sats=0 THEN 'no_identified_return'
            WHEN p.period='historical' AND p.recipient_outputs<>1 THEN 'multiple_recipients'
            ELSE 'individual_return' END AS disposition,
       CASE WHEN NOT p.in_source THEN 'outside_source'
            WHEN swept THEN 'consolidation'
            WHEN after_endpoint THEN 'after_endpoint'
            WHEN p.settlement_height>414707 THEN 'later_spend'
            WHEN disposition<>'individual_return' THEN disposition
            ELSE 'eligible' END AS eligibility
FROM joined_payments p LEFT JOIN rules r ON r.address=p.dice_address
LEFT JOIN independent_days d USING (bet_txid,bet_vout)
LEFT JOIN sweeps s ON s.spend=p.payout_txid
LEFT JOIN late l ON l.payment=p.bet_txid AND l.idx=p.bet_vout
LEFT JOIN transfers x ON x.bet_txid=p.bet_txid;
)SQL";

inline constexpr char validate_sweeps[] = R"SQL(
CREATE TEMP TABLE consolidation_check AS
WITH spending AS (
  SELECT DISTINCT h.spend,h.sid FROM closure.history h JOIN sweeps s ON h.spend=s.spend
), inputs AS (
  SELECT s.spend,unnest(t.vin) AS inp FROM spending s JOIN closure.tx t ON s.sid=t.id
)
SELECT s.spend,s.target_inputs,s.retained,count(*) AS observed_inputs,
       count(DISTINCT (inp[3],inp[4])) AS unique_inputs,sum(inp[2]) AS sats,s.input_sats
FROM inputs i JOIN sweeps s USING(spend)
GROUP BY ALL;
SELECT CASE WHEN count(*)=10 AND sum(observed_inputs)=1044 AND sum(retained)=169
       AND bool_and(observed_inputs=unique_inputs AND unique_inputs=target_inputs AND sats=input_sats)
       THEN true ELSE error('Sweep identity or amount mismatch') END FROM consolidation_check;
)SQL";

inline constexpr char stage_check[] = R"SQL(
CREATE TEMP VIEW candidate AS FROM './spill/evidence.parquet';
SELECT CASE WHEN count(*)=(SELECT count(*) FROM joined_payments)
       AND count(*) FILTER (WHERE roll_conflict OR threshold IS NULL)=0
       AND count(*) FILTER (WHERE swept AND old_win=0 AND after_endpoint)=85
       AND count(*) FILTER (WHERE swept AND old_win=0 AND NOT after_endpoint)=84
       AND count(*) FILTER (WHERE (swept AND old_win=1) OR
          (after_endpoint AND NOT swept AND old_win IS NOT NULL))=0
       AND count(*) FILTER (WHERE in_source AND disposition='individual_return' AND
          (target_inputs IS DISTINCT FROM 1 OR stake_sats<=0 OR recipient_outputs<1))=0
       THEN true ELSE error('Outpoint coverage or endpoint check failed') END FROM candidate;
SELECT CASE WHEN count(*)=0 THEN true ELSE error('Inconsistent per-sweep count') END
FROM (SELECT s.spend,s.retained,count(c.old_win) AS n FROM sweeps s
      LEFT JOIN candidate c ON c.payout_txid=s.spend GROUP BY s.spend,s.retained HAVING n<>s.retained);
)SQL";

inline void run_step(Database& db, const string& title, const string& sql) {
    auto begin = std::chrono::steady_clock::now();
    std::cerr << title << " ... " << std::flush;
    db.run(sql);
    auto elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now()-begin);
    std::cerr << elapsed.count() << " s\n";
}

inline void collect_inputs(Database& db) {
    run_step(db,"Address rules",catalog);
    run_step(db,"Historical targets and recipients",legacy_targets);
    run_step(db,"Historical amounts",legacy_payments);
    run_step(db,"Extension and cross-period keys",later_payments);
    run_step(db,"Old outcomes and exclusions",prior_labels);
}

inline void check_inputs(Database& db) {
    run_step(db,"Key and roll integrity",key_checks);
    run_step(db,"Ten settlement sweeps",validate_sweeps);
    run_step(db,"Independent roll days and transfers",attach_evidence);
    db.show("select count(*) as overlapping_raw_outpoints from cross_period");
}

inline void stage(Database& db) {
    if (fs::exists("spill/evidence.parquet")) throw std::runtime_error("Evidence already staged");
    collect_inputs(db);
    check_inputs(db);
    run_step(db,"Write evidence","COPY enriched TO 'spill/evidence.parquet' (FORMAT PARQUET)");
    run_step(db,"Check counts and endpoints",stage_check);
}
