#pragma once
#include "formula.hpp"

namespace history {
using Fields=std::array<Mask,12>;
constexpr std::array<const char*,12> labels={{
    "wf","wn","wc","wb","lf","ln","lc","refund","wa","wg","ld","normal"}};

inline Fields fields(const EvidenceBits& a) {
    return {a.wf,a.wn,a.wc,a.wb,a.lf,a.ln,a.lc,a.refund,a.wa,a.wg,a.ld,a.normal};
}

struct Columns {
    std::array<AmountColumn,12> target{};
    explicit Columns(duckdb_vector out) {
        for (size_t j=0;j<target.size();++j) target[j]=column(duckdb_struct_vector_get_child(out,j));
    }
    void insert(idx_t i,const EvidenceBits& outcome) {
        auto m=fields(outcome);
        for (size_t j=0;j<m.size();++j) target[j][i]=m[j];
    }
};

inline void evaluate(duckdb_function_info info,duckdb_data_chunk chunk,duckdb_vector out) try {
    Columns result(out);
    auto b=argument(chunk,0),r=argument(chunk,1),t=argument(chunk,2);
    for(idx_t i=0;i<duckdb_data_chunk_get_size(chunk);++i)
        result.insert(i,matches({b[i],r[i],t[i]}));
} catch(const std::exception& e){ duckdb_scalar_function_set_error(info,e.what()); }

inline void install(duckdb_connection db) {
    Native fun("history_masks",3,evaluate);
    std::array<duckdb_logical_type,12> types; types.fill(fun.number);
    auto names=labels;
    auto output=duckdb_create_struct_type(types.data(),names.data(),types.size());
    fun.add(db,output); duckdb_destroy_logical_type(&output);
}

constexpr char setup[]=R"SQL(
SET threads=1;
SET memory_limit='4GiB';
SET temp_directory='history/payouts/tmp';
SET preserve_insertion_order=false;
CREATE VIEW eligible AS
 SELECT bet_txid, bet_vout, threshold::BIGINT AS threshold, dice_address, bet_date,
        block_height, stake_sats::BIGINT AS stake_sats, payout_sats::BIGINT AS payout_sats,
        period, old_win, old_exclusion, original, recipient_outputs, funding_return_sats,
        payout_txid, right(bet_txid,1) IN ('0','2','4','6','8','a','c','e') AS discovery
 FROM 'outcomes.parquet' WHERE eligibility='eligible';
CREATE MACRO checked(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
)SQL";

constexpr char compare_all[]=R"SQL(
SELECT checked(count(*)=4828612 AND min(stake_sats)>0 AND min(payout_sats)>0
  AND bool_and(stake_sats<9223372036854775807//65536000 AND threshold BETWEEN 1 AND 64000)
  AND bool_and(bet_txid=lower(bet_txid)), 'input invariant') FROM eligible;
COPY (
    WITH evaluated AS (
      SELECT *,history_masks(stake_sats,payout_sats,threshold) AS m FROM eligible
    )
    SELECT * EXCLUDE(m), m.wf::USMALLINT AS wf,m.wn::USMALLINT AS wn,m.wc::USMALLINT AS wc,
           m.wb::USMALLINT AS wb,m.lf::USMALLINT AS lf,m.ln::USMALLINT AS ln,m.lc::USMALLINT AS lc,
           m.refund::USMALLINT AS refund,m.wa::USMALLINT AS wa,m.wg::USMALLINT AS wg,
           m.ld::USMALLINT AS ld,m.normal::USMALLINT AS normal
    FROM evaluated
) TO 'history/payouts/matches.parquet' (FORMAT PARQUET);
)SQL";

constexpr char check_all[]=R"SQL(
CREATE VIEW tested AS FROM 'history/payouts/matches.parquet';
SELECT checked(count(*)=4828612 AND count(wf)=count(*) AND count(DISTINCT threshold)=27
  AND countif(((wf & wb)!=wf) OR (threshold<>1 AND normal<>wf))=0,
  'saved masked arithmetic or population') FROM tested;
COPY (
 SELECT discovery,threshold,dice_address,count(*) payments, countif(wf>0) win_floor, countif(wn>0) win_nearest,
        countif(wc>0) win_ceiling,countif(wa>0) win_simple,countif(wg>0) win_expanded,
        countif(lf>0) loss_floor, countif(ln>0) loss_nearest, countif(lc>0) loss_ceiling,countif(ld>0) loss_trunc,
        countif(wb>0) win_bound, countif(refund>0) principal_like,
        countif((wf|lf|refund)=0) missing_floor, countif((wg|ld|refund)=0) missing_expanded,
        countif((wf|wn|wc|wa|wg|lf|ln|lc|ld|refund)=0) all_unmatched,
        countif(wf<>normal) threshold_1_exception
 FROM tested GROUP BY ALL ORDER BY threshold,discovery DESC
) TO 'history/payouts/amount-coverage.csv' (HEADER);
)SQL";
}
