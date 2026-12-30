#include "../../database.hpp"

constexpr char configure[] = R"SQL(
SET threads=1;
SET memory_limit='4GiB';
SET temp_directory='history/qa/temp';
CREATE MACRO require(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
CREATE MACRO bit_diff(m,flag,hit) AS ((m & flag)<>0) IS DISTINCT FROM hit;
CREATE MACRO truncated(x) AS floor(x)::BIGINT;
SELECT require(version()='v1.5.5','Expected DuckDB 1.5.5');
)SQL";

constexpr char inputs[] = R"SQL(
CREATE VIEW a AS FROM 'history/payouts/alternative.parquet';
CREATE VIEW m AS FROM 'history/payouts/matches.parquet';
CREATE TEMP TABLE coverage AS
  SELECT count(*) AS payments, count(DISTINCT (bet_txid,bet_vout)) AS outpoints,
    countif(discovery IS DISTINCT FROM (right(bet_txid,1) SIMILAR TO '[02468ace]')) AS wrong_split,
    (SELECT count(*) FROM m WHERE NOT coalesce(wa<=1023 AND wg<=1023 AND ld<=1023,false)) AS invalid_masks
  FROM a;
CREATE TEMP TABLE linked AS
  SELECT *, (SELECT count(*) FROM a ANTI JOIN m
      USING (bet_txid,bet_vout,threshold,stake_sats,payout_sats,discovery,wg,ld,refund,wf,lf,
             block_height,recipient_outputs)) AS discrepant_rows FROM coverage;
)SQL";

constexpr char check_linkage[] = R"SQL(
SELECT require(payments=4828612 AND outpoints=payments AND wrong_split=0 AND invalid_masks=0
   AND discrepant_rows=0,'Check outpoints, split and copied columns') FROM linked;
)SQL";

// H11. Compare the rational product with rounding intervals around the observed gross.
// Multiplication by 65536 only shifts the exponent of the binary64 constant 0.980.
constexpr char alternative[] = R"SQL(
CREATE TEMP TABLE alt_errors AS
WITH fractions AS (
  SELECT *, stake_sats::HUGEINT AS b, payout_sats::HUGEINT AS r, r+50000 AS g,
    CASE WHEN threshold=1 THEN b*64000 ELSE b*49*65536 END AS n,
    CASE WHEN threshold=1 THEN 1 ELSE 50*threshold END AS d,
    CASE WHEN threshold=1 THEN 64000.0::DOUBLE ELSE 64225.28::DOUBLE/threshold END AS ratio,
    truncated(stake_sats*ratio) AS binary_win,
    truncated(stake_sats*(1.0/200)) AS binary_loss
  FROM a
), residuals AS (
  SELECT *, n-g*d AS delta, b//200 AS loss_down, b%200 AS remainder FROM fractions
)
SELECT discovery, count(*) AS payments,
  countif(alt_wf IS DISTINCT FROM (delta>=0 AND delta<d)) AS wrong_wf,
  countif(alt_wn IS DISTINCT FROM (2*delta>=-d AND 2*delta<d)) AS wrong_wn,
  countif(alt_wc IS DISTINCT FROM (delta> -d AND delta<=0)) AS wrong_wc,
  countif(alt_wb IS DISTINCT FROM (delta<d)) AS wrong_wb,
  countif(alt_wg IS DISTINCT FROM (g=binary_win)) AS wrong_wg,
  countif(alt_lf IS DISTINCT FROM (r=greatest(1,loss_down-50000))) AS wrong_lf,
  countif(alt_ln IS DISTINCT FROM (r=greatest(1,loss_down+if(remainder>=100,1,0)-50000))) AS wrong_ln,
  countif(alt_lc IS DISTINCT FROM (r=greatest(1,loss_down+if(remainder>0,1,0)-50000))) AS wrong_lc,
  countif(alt_ld IS DISTINCT FROM (r=greatest(1,binary_loss-50000))) AS wrong_ld,
  countif(residual_floor IS DISTINCT FROM g-(n//d)) AS wrong_floor_residual,
  countif(residual_trunc IS DISTINCT FROM g-binary_win) AS wrong_float_residual
FROM residuals GROUP BY discovery;
)SQL";

constexpr char check_alternative[] = R"SQL(
SELECT require(count(*)=2 AND sum(payments)=(SELECT count(*) FROM a) AND
  sum(wrong_wf+wrong_wn+wrong_wc+wrong_wb+wrong_wg+wrong_lf+wrong_ln+wrong_lc+wrong_ld+
      wrong_floor_residual+wrong_float_residual)=0,'H11 comparison error') FROM alt_errors;
)SQL";

// Keep the two winning expressions distinct. The winning offset is zero for BTC-2
// even though its separate check for a losing payment uses 0.005.
constexpr char floats[] = R"SQL(
CREATE TEMP TABLE binary_errors AS
WITH rules AS (
  SELECT id, 1 << (id-1)::INTEGER AS flag, fee, minimum,
    coefficient::DOUBLE AS c, win_offset::DOUBLE AS k, edge::DOUBLE AS h,
    CASE WHEN id=1 THEN 268.0/65536 WHEN id=3 THEN 1.0/100 ELSE 1.0/200 END AS loss
  FROM (VALUES
    (1,      0,    1, 0.000, 0.000, 0.000),
    (2,      0,    1, 0.990, 0.000, 0.010),
    (3,  50000,    1, 0.975, 0.010, 0.015),
    (4,  50000,    1, 0.980, 0.005, 0.015),
    (5,  50000,    1, 0.965, 0.005, 0.030),
    (6,  50000,    1, 0.976, 0.005, 0.019),
    (7,      0,    1, 0.976, 0.005, 0.019),
    (8,      0, 5430, 0.976, 0.005, 0.019),
    (9,      0, 5460, 0.976, 0.005, 0.019),
    (10, 10000, 5460, 0.976, 0.005, 0.019)
  ) AS s(id,fee,minimum,coefficient,win_offset,edge)
), rates AS (
  SELECT id, flag, stake_sats::DOUBLE AS b, threshold/65536 AS p, payout_sats AS r,
    r+fee AS g, fee, minimum, loss, wa,wg,ld,
    CASE WHEN threshold=1 THEN 64000 WHEN id=1 THEN 65000/threshold ELSE k+c/p END AS simple,
    CASE WHEN threshold=1 THEN 64000 WHEN id=1 THEN 65000/threshold
         ELSE ((1-h)-k*(1-p))/p END AS expanded
  FROM m CROSS JOIN rules
)
SELECT id, count(*) AS tested,
  countif(bit_diff(wa,flag,g=truncated(b*simple))) AS wrong_wa,
  countif(bit_diff(wg,flag,g=truncated(b*expanded))) AS wrong_wg,
  countif(bit_diff(ld,flag,r=greatest(minimum,truncated(b*loss)-fee))) AS wrong_ld
FROM rates GROUP BY id;
)SQL";

constexpr char check_floats[] = R"SQL(
SELECT require(count(*)=10 AND min(tested)=(SELECT count(*) FROM m) AND max(tested)=min(tested)
  AND sum(wrong_wa+wrong_wg+wrong_ld)=0,'Binary64 comparison error') FROM binary_errors;
)SQL";

constexpr char examples[] = R"SQL(
CREATE VIEW m AS SELECT * FROM (VALUES
  (32000,1000000,1962039, 8, 8,0),
  (32000,1000000,1962040, 0, 0,0),
  (32768,1000000,1914999, 8, 0,0),
  (32768,1000000,1915000, 0, 8,0),
  (32768,1000000,1906999,32, 0,0),
  (32768,1000000,1907000, 0,32,0),
  (32768,1000000,   5000, 0, 0,66)
) AS v(threshold,stake_sats,payout_sats,wa,wg,ld);
CREATE VIEW a AS SELECT * FROM (VALUES
  (true,      1,       2,  78000, true,true,true,true,true, false,false,false,false,0,0),
  (true,  32000, 1000000,1957040, true,true,true,true,true, false,false,false,false,0,0),
  (false, 32768,  100001, 146002, false,true,true,true,false, false,false,false,false,1,1),
  (false, 32768,10000300,      2, false,false,false,false,false, false,true,true,false,-19550586,-19550586)
) AS v(discovery,threshold,stake_sats,payout_sats,alt_wf,alt_wn,alt_wc,alt_wb,alt_wg,
       alt_lf,alt_ln,alt_lc,alt_ld,residual_floor,residual_trunc);
)SQL";

void check_inputs(Database& db) {
    db.run(inputs);
    db.show("FROM linked");
    db.run(check_linkage);
}

void verify_arithmetic(Database& db) {
    db.show(string(alternative)+"FROM alt_errors ORDER BY discovery DESC");
    db.run(check_alternative);
    db.show(string(floats)+"FROM binary_errors ORDER BY id");
    db.run(check_floats);
}

void verify(bool test) {
    Database db;
    db.run(configure);
    if (test) db.run(examples);
    else check_inputs(db);
    verify_arithmetic(db);
}

int main(int argc, char** argv) try {
    if (argc>2 || (argc==2 && string(argv[1])!="--test"))
        throw std::runtime_error("Usage: arithmetic-floats.exe [--test]");
    verify(argc==2);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
