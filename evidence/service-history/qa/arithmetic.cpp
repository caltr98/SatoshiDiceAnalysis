#include "../../database.hpp"

// H1 to H3 in DECISIONS.md. Run from the audit directory with the local DuckDB DLL.
constexpr char config[] = R"SQL(
SET threads=1;
SET memory_limit='4GiB';
SET temp_directory='history/qa/temp';
CREATE MACRO require(ok, msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
SELECT require(version()='v1.5.5', 'Unexpected DuckDB version');
CREATE MACRO mask_ok(m) AS coalesce(m BETWEEN 0 AND 1023,false);
CREATE MACRO differs(m,flag,hit) AS ((m & flag)<>0) IS DISTINCT FROM hit;
)SQL";

constexpr char files[] = R"SQL(
CREATE VIEW payments AS FROM 'history/payouts/matches.parquet';
CREATE VIEW eligible AS
  SELECT bet_txid, bet_vout, threshold, stake_sats, payout_sats
  FROM 'outcomes.parquet' WHERE eligibility='eligible';
CREATE TEMP TABLE coverage AS
  SELECT count(*) AS payments_n, count(DISTINCT (bet_txid,bet_vout)) AS outpoints,
    count(DISTINCT threshold) AS thresholds,
    count(*) FILTER (WHERE bet_txid IS NULL OR bet_vout IS NULL
      OR NOT coalesce(threshold>0 AND stake_sats>0 AND payout_sats>0,false)) AS invalid_inputs,
    count(*) FILTER (WHERE NOT (mask_ok(wf) AND mask_ok(wn) AND mask_ok(wc) AND mask_ok(wb)
      AND mask_ok(lf) AND mask_ok(ln) AND mask_ok(lc) AND mask_ok(refund))) AS invalid_masks
  FROM payments;
)SQL";

// Each distinct payment must have a source row. Equal row counts rule out extras.
constexpr char linkage[] = R"SQL(
CREATE TEMP TABLE reconciliation AS
  SELECT *, (SELECT count(*) FROM eligible) AS eligible_n,
    (SELECT count(*) FROM payments ANTI JOIN eligible
      USING (bet_txid,bet_vout,threshold,stake_sats,payout_sats)) AS discrepant_rows
  FROM coverage;
)SQL";

constexpr char check_coverage[] = R"SQL(
SELECT require(payments_n=4828612 AND eligible_n=payments_n AND outpoints=payments_n
  AND thresholds=27 AND invalid_inputs=0 AND invalid_masks=0 AND discrepant_rows=0,
  'Check input coverage, mask range and linked payments') FROM reconciliation;
)SQL";

// Hand-computed examples cover the 64000x exception, uncapped returns, minima,
// half-satoshi ties, the 64000 threshold and the deduction from principal.
constexpr char fixtures[] = R"SQL(
CREATE VIEW payments AS SELECT * FROM (VALUES
  (1,          1, 64000, 451,451,451,1023,   0,  0,  0,  0),
  (1,          1,     1,   0,  0,  0,   0, 127,127,127,451),
  (64000,1200100,  6000,   0,  0,  0,   0, 450,  0,  0,  0),
  (64000,1200100,  6001,   0,  0,  0,   0,   0,450,450,  0),
  (32768, 100500,196679,   0,448,448,1020,   0,  0,  0,  0),
  (64000, 100000,100442, 448,448,  0,1020,   0,  0,  0,  0),
  (32768, 100000, 90000,   0,  0,  0,   0,   0,  0,  0,512),
  (32768, 100000, 50000,   0,  0,  0,   0,   0,  0,  0, 60)
) AS rows(threshold,stake_sats,payout_sats,wf,wn,wc,wb,lf,ln,lc,refund);
)SQL";

constexpr char compare[] = R"SQL(
CREATE TEMP TABLE discrepancies AS
WITH schedules AS (
  SELECT id, 1 << (id-1)::INTEGER AS flag,
    CASE WHEN id BETWEEN 3 AND 6 THEN 50000 WHEN id=10 THEN 10000 ELSE 0 END AS fee,
    CASE WHEN id=8 THEN 5430 WHEN id>=9 THEN 5460 ELSE 1 END AS minimum
  FROM range(1,11) AS btc(id)
), inputs AS (
  SELECT wf,wn,wc,wb,lf,ln,lc,refund, id, flag, fee, minimum,
    stake_sats::HUGEINT AS b, threshold::HUGEINT AS t, payout_sats::HUGEINT AS r
  FROM payments CROSS JOIN schedules
), fractions AS (
  SELECT *, b * CASE
    WHEN t=1 THEN 64000
    WHEN id=1 THEN 65000
    WHEN id=2 THEN 99*65536
    WHEN id=3 THEN 975*65536 + 10*t
    WHEN id=4 THEN 980*65536 + 5*t
    WHEN id=5 THEN 965*65536 + 5*t
    ELSE 976*65536 + 5*t END AS win_num,
    CASE WHEN t=1 THEN 1 WHEN id=1 THEN t WHEN id=2 THEN 100*t ELSE 1000*t END AS win_den,
    CASE WHEN id=1 THEN 268*b ELSE b END AS loss_num,
    CASE WHEN id=1 THEN 65536 WHEN id=3 THEN 100 ELSE 200 END AS loss_den
  FROM inputs
), rounded AS (
  SELECT *, win_num//win_den AS win_down, loss_num//loss_den AS loss_down,
    win_num%win_den AS win_rem, loss_num%loss_den AS loss_rem
  FROM fractions
)
SELECT id, count(*) AS tested,
  countif(differs(wf,flag,r+fee=win_down)) AS wrong_wf,
  countif(differs(wn,flag,r+fee=win_down+if(2*win_rem>=win_den,1,0))) AS wrong_wn,
  countif(differs(wc,flag,r+fee=win_down+if(win_rem>0,1,0))) AS wrong_wc,
  countif(differs(wb,flag,r+fee>=win_down)) AS wrong_wb,
  countif(differs(lf,flag,r=greatest(minimum,loss_down-fee))) AS wrong_lf,
  countif(differs(ln,flag,r=greatest(minimum,loss_down+if(2*loss_rem>=loss_den,1,0)-fee))) AS wrong_ln,
  countif(differs(lc,flag,r=greatest(minimum,loss_down+if(loss_rem>0,1,0)-fee))) AS wrong_lc,
  countif(differs(refund,flag,r+fee=b)) AS wrong_refund
FROM rounded GROUP BY id;
)SQL";

constexpr char check_masks[] = R"SQL(
SELECT require(count(*)=10 AND min(tested)=(SELECT count(*) FROM payments)
  AND max(tested)=min(tested)
  AND sum(wrong_wf+wrong_wn+wrong_wc+wrong_wb+wrong_lf+wrong_ln+wrong_lc+wrong_refund)=0,
  'Payment arithmetic mismatch') FROM discrepancies;
)SQL";

void check_inputs(Database& db) {
    db.run(files);
    db.run(linkage);
    db.show("FROM reconciliation");
    db.run(check_coverage);
}

void check_masks_and_report(Database& db) {
    db.show(string(compare)+"FROM discrepancies ORDER BY id");
    db.run(check_masks);
}

void verify(bool test) {
    Database db;
    db.run(config);
    if (test) db.run(fixtures);
    else check_inputs(db);
    check_masks_and_report(db);
}

int main(int argc, char** argv) try {
    if (argc>2 || (argc==2 && string(argv[1])!="--test"))
        throw std::runtime_error("Usage: arithmetic.exe [--test]");
    verify(argc==2);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
