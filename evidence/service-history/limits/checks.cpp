#include "../../database.hpp"

constexpr char saved[] = R"SQL(
CREATE VIEW returns_by_day AS FROM 'history/limits/by_day.csv';
CREATE VIEW exceptions AS FROM 'history/limits/exceptions.parquet';
CREATE TABLE dates AS
SELECT min(observed_at::DATE) FILTER(post_no=419) AS first_edge,
       min(observed_at::DATE) FILTER(post_no=534) AS next_edge,
       min(observed_at::DATE) FILTER(post_no=879) AS minimum_day,
       min(observed_at::DATE) FILTER(post_no=1795) AS availability_day
FROM 'history/limits/notices.csv';
CREATE VIEW change_days AS
SELECT CASE WHEN threshold=64000 AND bet_day=first_edge THEN 'three_percent_notice'
            WHEN threshold=64000 AND bet_day>first_edge AND bet_day<next_edge THEN 'between_edge_notices'
            WHEN threshold=64000 AND bet_day=next_edge THEN 'one_point_nine_notice'
            WHEN band='100000_to_999999' AND bet_day=minimum_day THEN 'minimum_report'
            WHEN band<>'at_least_1000000' AND bet_day>minimum_day THEN 'after_minimum_report'
            WHEN 100*threshold<65536 AND bet_day>=availability_day AND band='at_least_1000000'
                 THEN 'at_least_1m_since_delisting_report'
       END AS episode,r.*
FROM returns_by_day r CROSS JOIN dates;
CREATE VIEW exceptions_after_report AS
SELECT e.* FROM exceptions e CROSS JOIN dates WHERE stake_sats<1000000 AND bet_day>minimum_day
  AND return_type IN ('above_principal','other_below');
)SQL";

constexpr char saved_checks[] = R"SQL(
SELECT CASE WHEN count(*)=count(DISTINCT (bet_txid,bet_vout))
            AND count(*) FILTER(return_type='unattributed')=1953
            AND count(*) FILTER(swept)=323 AND count(DISTINCT payout_txid) FILTER(swept)=10
            AND count(*) FILTER(principal_candidates>0)=(SELECT sum(separate_principal_candidates) FROM 'history/limits/coverage.csv')
            AND count(*) FILTER(stake_sats<1000000)=(SELECT sum(payments) FROM returns_by_day WHERE band<>'at_least_1000000')
            AND count(*) FILTER(sample_role<>IF(regexp_matches(bet_txid,'[02468ace]$'),'discovery','check'))=0
       THEN true ELSE error('Exception coverage failure') END FROM exceptions;
SELECT CASE WHEN count(*)=0 THEN true ELSE error('Address totals disagree') END
FROM (SELECT threshold,dice_address,sample_role,band,return_type,sum(payments) AS n
      FROM returns_by_day GROUP BY ALL) d
FULL JOIN 'history/limits/by_address.csv' a USING(threshold,dice_address,sample_role,band,return_type)
WHERE d.n IS DISTINCT FROM a.payments;
SELECT CASE WHEN sum(payments)=4830565 AND sum(payments) FILTER(return_type<>'unattributed')=4828612
             AND count(DISTINCT threshold)=27 THEN true ELSE error('Invalid counts') END FROM returns_by_day;
)SQL";

constexpr char review_outputs[] = R"SQL(
COPY (SELECT episode,sample_role,return_type,sum(payments) AS payments,
             min(first_block) AS first_block,max(last_block) AS last_block,
             sum(known_spend_heights) AS known_spend_heights,
             min(first_spend_block) AS first_spend_block,max(last_spend_block) AS last_spend_block
      FROM change_days WHERE episode IS NOT NULL GROUP BY ALL ORDER BY episode,sample_role,return_type)
TO 'history/limits/report_checks.csv' (HEADER);
COPY (SELECT sample_role,band,return_type,sum(payments) AS payments,
             min(first_block) AS first_block,max(last_block) AS last_block,
             sum(known_spend_heights) AS known_spend_heights,
             min(first_spend_block) AS first_spend_block,max(last_spend_block) AS last_spend_block
      FROM returns_by_day GROUP BY ALL ORDER BY sample_role,band,return_type)
TO 'history/limits/amounts.csv' (HEADER);
COPY (FROM exceptions_after_report ORDER BY block_height,bet_txid,bet_vout)
TO 'history/limits/small_exceptions.csv' (HEADER);
)SQL";

void check(Database& db) {
    db.run(saved);
    db.run(saved_checks);
    db.run(review_outputs);
    db.show("FROM 'history/limits/report_checks.csv'");
}

int main() try {
    Database db;
    db.run("SET threads=8; SET memory_limit='4GiB'; SET temp_directory='history/limits/temp'");
    check(db);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
