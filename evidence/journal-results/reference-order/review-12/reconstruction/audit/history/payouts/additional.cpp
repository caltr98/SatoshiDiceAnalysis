#include "../../database.hpp"

constexpr char prepare[]=R"SQL(
SET threads=1;
SET memory_limit='4GiB';
SET temp_directory='history/payouts/tmp';
SET preserve_insertion_order=false;
CREATE MACRO checked(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
CREATE VIEW alternatives AS
WITH base AS (
 SELECT bet_txid,bet_vout,threshold,stake_sats,payout_sats,block_height,discovery,recipient_outputs,
   wg,ld,refund,wf,lf,
   CASE WHEN threshold=1 THEN 64000::HUGEINT ELSE 980::HUGEINT*65536 END AS n,
   CASE WHEN threshold=1 THEN 1 ELSE 1000*threshold END AS d,
   CASE WHEN threshold=1 THEN 64000.0::DOUBLE ELSE 0.980::DOUBLE/(threshold/65536.0) END AS mult,
   stake_sats*n AS product,payout_sats+50000 AS adjusted
 FROM 'history/payouts/matches.parquet'
)
SELECT bet_txid,bet_vout,threshold,stake_sats,payout_sats,block_height,discovery,recipient_outputs,
       wg,ld,refund,wf,lf,
       adjusted=product//d AS alt_wf,
       adjusted=(2*product+d)//(2*d) AS alt_wn,
       adjusted=(product+d-1)//d AS alt_wc,
       adjusted>=product//d AS alt_wb,
       adjusted=trunc(mult*stake_sats)::BIGINT AS alt_wg,
       payout_sats=greatest(1,stake_sats//200-50000) AS alt_lf,
       payout_sats=greatest(1,(stake_sats+100)//200-50000) AS alt_ln,
       payout_sats=greatest(1,(stake_sats+199)//200-50000) AS alt_lc,
       payout_sats=greatest(1,trunc(stake_sats*0.005::DOUBLE)::BIGINT-50000) AS alt_ld,
       adjusted-(product//d)::BIGINT AS residual_floor,
       adjusted-trunc(mult*stake_sats)::BIGINT AS residual_trunc
FROM base;
)SQL";

constexpr char create_all[]=R"SQL(
COPY alternatives TO 'history/payouts/alternative.parquet' (FORMAT PARQUET);
)SQL";

constexpr char checks[]=R"SQL(
CREATE VIEW a AS FROM 'history/payouts/alternative.parquet';
SELECT checked(count(*)=4828612 AND bool_and(alt_lf=((lf&56)>0) AND alt_ld=((ld&56)>0))
  AND bool_and(alt_wf=(residual_floor=0) AND alt_wg=(residual_trunc=0))
  AND bool_and(alt_wb=(residual_floor>=0)) AND bool_and(NOT alt_wf OR alt_wb)
  AND countif(threshold=32768 AND alt_wf<>((wf&4)>0))=0,
  'alternative loss identity, winning ratio, or population changed') FROM a;
SELECT checked(countif(alt_wg AND threshold=32000 AND stake_sats=1000000 AND payout_sats=1957040)>0
  AND countif(alt_wg AND threshold=64000 AND stake_sats=9950000 AND payout_sats=9935024)>0,
  'independently documented examples missing') FROM a;
COPY (
 SELECT discovery,threshold,count(*) AS payments,countif(alt_wf) AS exact_floor,
 countif(alt_wn) AS nearest_satoshi,countif(alt_wc) AS ceiling_satoshi,countif(alt_wg) AS truncated,
 countif(alt_wb) AS lower_bound,countif(alt_lf) AS lost_floor,countif(alt_ld) AS lost_trunc,
 countif((wg&4)>0 AND alt_wg) AS agree_win,countif((wg&4)>0 AND NOT alt_wg) AS original_only,
 countif(alt_wg AND (wg&4)=0) AS alternative_only,
 countif((wg|ld|refund)=0 AND alt_wg) AS newly_reproduced,
 countif((wg|ld|refund)=0 AND NOT alt_wg AND NOT alt_ld) AS unexplained,
 min(block_height) FILTER((wg|ld|refund)=0 AND alt_wg) AS first_new_height,
 max(block_height) FILTER((wg|ld|refund)=0 AND alt_wg) AS last_new_height
 FROM a GROUP BY ALL ORDER BY threshold,discovery DESC
) TO 'history/payouts/alternative.csv' (HEADER);
COPY (
 SELECT * FROM a WHERE (wg|ld|refund)=0 OR (wg&4)>0 OR alt_wg
 ORDER BY block_height,bet_txid,bet_vout
) TO 'history/payouts/alternative-examples.csv' (HEADER);
)SQL";

constexpr char totals[]=R"SQL(
COPY (
 SELECT discovery,count(*) AS payments,countif((wg|ld|refund)=0) AS unexplained_before,
        countif((wg|ld|refund)=0 AND alt_wg) AS added_wins,
        countif((wg|ld|refund)=0 AND NOT alt_wg AND NOT alt_ld) AS remaining,
        countif((wg|ld|refund)=0 AND NOT alt_wg AND NOT alt_ld AND recipient_outputs>1) AS multi_recipient,
        countif((wf|lf|refund)=0 AND NOT alt_wf AND NOT alt_lf) AS floor_unexplained
 FROM a GROUP BY ALL ORDER BY discovery DESC
) TO 'history/qa/alternative.csv' (HEADER);
)SQL";

int main(int argc,char** argv) try {
    Database db;
    db.run(prepare);
    if (argc==2 && string(argv[1])=="run") db.run(create_all);
    db.run(checks); db.run(totals);
    db.show("FROM 'history/qa/alternative.csv'");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
