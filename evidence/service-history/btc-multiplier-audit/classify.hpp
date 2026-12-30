#pragma once
#include "native.hpp"
#include "reconcile.hpp"

inline constexpr char evidence_view[] = R"SQL(
CREATE VIEW evidence AS FROM './spill/evidence.parquet';
CREATE VIEW calculated AS
WITH raw AS (
  SELECT *, amounts_sats(stake_sats,published_numerator,threshold) AS a FROM evidence
)
SELECT * EXCLUDE(a),a.*,
       CASE WHEN model_applicable THEN a.model_floor ELSE a.menu_floor END AS precise_floor,
       CASE WHEN model_applicable THEN a.model_nearest ELSE a.menu_nearest END AS precise_nearest,
       CASE WHEN model_applicable THEN a.model_ceiling ELSE a.menu_ceiling END AS precise_ceiling,
       CASE WHEN model_applicable THEN a.model_tie ELSE a.menu_tie END AS precise_tie,
       CASE WHEN model_applicable THEN (5*threshold+976*65536)::BIGINT
            ELSE published_numerator END AS precise_numerator,
       CASE WHEN model_applicable THEN 1000*threshold ELSE 1000 END AS precise_denominator,
       CASE WHEN eligibility='eligible' THEN payout_sats ELSE 0 END AS test_paid
FROM raw;
)SQL";

// Keep all alternatives. A possible deduction does not become an observed fee.
inline constexpr char payment_views[] = R"SQL(
CREATE MACRO ratio_for(amount,fee,stake,num,denom) AS
      ((amount+fee)::DOUBLE * denom / nullif(stake*num,0));
CREATE MACRO evidence_name(bits) AS
   CASE bits WHEN 0 THEN 'no_match' WHEN 1 THEN 'win_only' WHEN 2 THEN 'loss_only'
             WHEN 3 THEN 'win_or_loss' WHEN 4 THEN 'refund_only' WHEN 5 THEN 'win_or_refund'
             WHEN 6 THEN 'loss_or_refund' WHEN 7 THEN 'win_loss_or_refund' END;
CREATE TEMP VIEW floor_cases AS
SELECT *,
       labels_sats(stake_sats,test_paid,menu_floor,loss_floor,0) AS menu_0,
       labels_sats(stake_sats,test_paid,menu_floor,loss_floor,10000) AS menu_10000,
       labels_sats(stake_sats,test_paid,menu_floor,loss_floor,50000) AS menu_50000,
       labels_sats(stake_sats,test_paid,precise_floor,loss_floor,0) AS precise_0,
       labels_sats(stake_sats,test_paid,precise_floor,loss_floor,10000) AS precise_10000,
       labels_sats(stake_sats,test_paid,precise_floor,loss_floor,50000) AS precise_50000,
       menu_0 | menu_10000 | menu_50000 AS menu_possible,
       precise_0 | precise_10000 | precise_50000 AS precise_possible
FROM calculated;

CREATE TEMP VIEW classified AS
SELECT * EXCLUDE(test_paid,roll_conflict),
       CASE WHEN eligibility='eligible' THEN menu_floor-payout_sats END AS menu_delta,
       CASE WHEN eligibility='eligible' THEN precise_floor-payout_sats END AS precise_delta,
       CASE WHEN eligibility='eligible' THEN evidence_name(menu_possible | precise_possible) END AS possible,
       CASE WHEN eligibility='eligible' THEN evidence_name(precise_possible) END AS precise_evidence,
       CASE WHEN eligibility='eligible' THEN evidence_name(menu_possible) END AS menu_evidence,
       CASE WHEN eligibility='eligible' THEN menu_0=menu_10000 AND menu_0=menu_50000
           AND menu_0=precise_0 AND menu_0=precise_10000 AND menu_0=precise_50000 END AS same_floor_evidence,
       CASE WHEN swept THEN 'consolidation'
            WHEN disposition='unspent' THEN 'unspent'
            WHEN after_endpoint THEN 'post_service_payment'
            WHEN eligibility<>'eligible' THEN 'unresolved'
            WHEN possible='win_only' THEN 'win_candidate'
            WHEN possible='loss_only' THEN 'loss_candidate'
            WHEN possible='refund_only' THEN 'refund_candidate'
            ELSE 'unresolved' END AS proposed,
       old_win IS NOT NULL AND NOT swept AND NOT after_endpoint AS retained_after_sweeps,
       CASE WHEN old_win IS NULL THEN false ELSE in_source AND eligibility='eligible'
            AND independent_win IS NOT NULL END AS paired_validation
FROM floor_cases;
)SQL";

inline string ratios(const string& prefix,const string& num, const string& denom) {
    string cols;
    for (string fee : {"0","10000","50000"})
        cols+=", CASE WHEN eligibility='eligible' THEN ratio_for(payout_sats,"+fee+",stake_sats,"
            +num+","+denom+") END AS "+prefix+"_ratio_"+fee;
    return cols;
}

inline string export_candidates() {
    string columns = ratios("menu","published_numerator","1000");
    columns += ratios("precise","precise_numerator","precise_denominator");
    return "COPY (SELECT * "+columns+" FROM classified) TO 'outcomes.parquet' (FORMAT PARQUET)";
}

inline constexpr char results_view[] = R"SQL(
CREATE VIEW results AS FROM 'outcomes.parquet';
)SQL";

inline constexpr char validate_results[] = R"SQL(
SELECT CASE WHEN count(*)=(SELECT count(*) FROM evidence) AND sum(in_source)=4829637
       AND sum(retained_after_sweeps)=4797879 AND count(*) FILTER(WHERE proposed IS NULL)=0
       AND count(*) FILTER(WHERE swept AND proposed<>'consolidation')=0
       AND count(*) FILTER(WHERE proposed IN ('win_candidate','loss_candidate') AND
          (eligibility<>'eligible' OR payout_sats<=0 OR after_endpoint OR swept))=0
       AND count(*) FILTER(WHERE threshold=1 AND precise_floor<>menu_floor)=0
       THEN true ELSE error('Invalid output classification') END FROM results;
SELECT CASE WHEN count(*)=1 AND min(precise_delta)=10000 AND min(menu_delta)=14745
       AND min(precise_10000)=1 AND min(menu_10000)=0 AND min(settlement_height)=414707
       THEN true ELSE error('Final payment reconstruction failed') END
FROM results WHERE bet_txid='2b02f520e8812060bf0988475e00efea965f4aa7f179f2d298c004a9f858c1f9'
AND bet_vout=0;
)SQL";

inline constexpr char write_exclusions[] = R"SQL(
COPY (SELECT bet_txid,bet_vout,dice_address,bet_date,block_height,payout_txid,settlement_height,
         stake_sats,payout_sats,miner_fee_sats,funding_return_sats,original,old_exclusion,
         disposition,eligibility,possible,proposed,period,swept,after_endpoint,roll_status,
         independent_win,possible_separate_txids,principal_candidates,retained_after_sweeps,
         proposed NOT IN ('win_candidate','loss_candidate') AS withheld_by_evidence
      FROM results WHERE old_exclusion IS NOT NULL OR proposed NOT IN ('win_candidate','loss_candidate'))
TO 'exclusions.parquet' (FORMAT PARQUET);
)SQL";

inline void check_native(Database& db) {
    verify_amounts();
    verify_labels();
    verify_overlaps();
    db.run("SELECT CASE WHEN sum(labels_sats(i,1947000,1957000,5000,10000))=100 "
           "THEN true ELSE error('Native vector mismatch') END FROM range(1000000,1000100) t(i)");
}

inline void create_results(Database& db) {
    if (fs::exists("outcomes.parquet")) throw std::runtime_error("Outcomes already present");
    check_native(db);
    db.run(string(evidence_view)+payment_views);
    run_step(db,"Calculate all outcomes",export_candidates());
    run_step(db,"Verify and preserve exclusions",string(results_view)+validate_results+write_exclusions);
}
