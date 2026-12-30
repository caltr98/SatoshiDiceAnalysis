#include "database.hpp"

// Independent checks read the finished files. Nothing here calls the payout UDF.
constexpr char tables[] = R"SQL(
CREATE VIEW r AS FROM 'outcomes.parquet';
CREATE VIEW e AS FROM 'exclusions.parquet';
CREATE VIEW m AS FROM read_csv('multipliers.csv',header=true);
CREATE VIEW d AS FROM read_csv('deductions.csv',header=true,types={'month_utc':'VARCHAR'});
CREATE VIEW c AS FROM read_csv('classification-changes.csv',header=true);
CREATE VIEW v AS FROM read_csv('roll-validation.csv',header=true,sample_size=-1);
CREATE MACRO checked(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
)SQL";

constexpr char population[] = R"SQL(
SELECT checked(count(*)=4830565 AND count(DISTINCT (bet_txid,bet_vout))=count(*)
  AND count(DISTINCT dice_address)=27 AND sum(in_source)=4829637
  AND count(old_win)=4798048 AND sum(old_win)=2167734 AND count(old_exclusion)=31589
  AND sum(retained_after_sweeps)=4797879 AND sum(paired_validation)=4650975
  AND count(*) FILTER(eligibility='eligible')=4828612
  AND count(*) FILTER(eligibility='eligible' AND independent_win IS NOT NULL)=4672653
  AND count(*) FILTER(swept)=323 AND count(*) FILTER(swept AND old_win=0)=169
  AND count(*) FILTER(eligibility='eligible' AND (swept OR after_endpoint OR payout_sats IS NULL
      OR payout_sats<=0 OR target_inputs IS DISTINCT FROM 1 OR NOT in_source))=0,
  'Outpoint, population or eligibility error') FROM r;
SELECT checked(count(*)=0,'Two payments share an eligible spend') FROM
  (SELECT payout_txid FROM r WHERE eligibility='eligible' GROUP BY 1 HAVING count(*)<>1);
SELECT checked(count(*)=0,'Invalid independent roll')
FROM r WHERE independent_win IS DISTINCT FROM
  CASE WHEN hour(bet_date)<>0 OR previous_day_win=block_day_win THEN block_day_win END
  OR paired_validation IS DISTINCT FROM
     (independent_win IS NOT NULL AND old_win IS NOT NULL AND eligibility='eligible');
)SQL";

constexpr char exclusions[] = R"SQL(
CREATE VIEW excluded AS SELECT bet_txid,bet_vout,proposed,old_exclusion,
        proposed NOT IN ('win_candidate','loss_candidate') AS withheld_by_evidence
    FROM r WHERE old_exclusion IS NOT NULL OR proposed NOT IN ('win_candidate','loss_candidate');
CREATE VIEW saved AS SELECT bet_txid,bet_vout,proposed,old_exclusion,withheld_by_evidence FROM e;
SELECT checked(count(*)=0,'Exclusion membership error') FROM (
  (FROM excluded EXCEPT ALL FROM saved) UNION ALL (FROM saved EXCEPT ALL FROM excluded));
SELECT checked(count(*)=182709 AND sum(withheld_by_evidence)=181902,'Exclusion count') FROM e;
SELECT checked(count(*)=1 AND min(precise_floor)=14599894 AND min(menu_floor)=14604639
      AND min(payout_sats)=14589894 AND min(block_height)=414702 AND min(settlement_height)=414707
      AND min(payout_txid)='eba206ca240f29eb625cf4b6e8c73a7ee80726b612467565456c9f538c868572',
      'Endpoint transaction') FROM r
WHERE bet_txid='2b02f520e8812060bf0988475e00efea965f4aa7f179f2d298c004a9f858c1f9' AND bet_vout=0;
)SQL";

constexpr char arithmetic[] = R"SQL(
CREATE MACRO round_ok(n,d,f,h,c,t) AS
      (f=n//d AND h=(2*n+d)//(2*d) AND c=(n+d-1)//d AND t=(2*(n%d)=d)::BIGINT);
WITH amounts AS (
 SELECT *,stake_sats::HUGEINT AS b, threshold::HUGEINT AS z FROM r
)
SELECT checked(bool_and(coalesce(
  round_ok(b*published_numerator,1000,menu_floor,menu_nearest,menu_ceiling,menu_tie)
  AND round_ok(b*(z*5+976*65536),z*1000,model_floor,model_nearest,model_ceiling,model_tie)
  AND round_ok(b,200,loss_floor,loss_nearest,loss_ceiling,loss_tie)
  AND round_ok(b*precise_numerator,precise_denominator,precise_floor,precise_nearest,precise_ceiling,precise_tie)
  AND model_applicable=(threshold<>1)
  AND precise_floor=if(threshold=1,menu_floor,model_floor),false)),
  'Rounding or published exception') FROM amounts;
CREATE MACRO expected_mask(p,b,w,f) AS
   (if(p+f>=w,1,0) + if(p IN (greatest(1,b//200-f),greatest(5460,b//200-f)),2,0)
      + if(b=p+f,4,0));
SELECT checked(bool_and(coalesce(
   menu_0=expected_mask(payout_sats,stake_sats,menu_floor,0)
   AND menu_10000=expected_mask(payout_sats,stake_sats,menu_floor,10000)
   AND menu_50000=expected_mask(payout_sats,stake_sats,menu_floor,50000)
   AND precise_0=expected_mask(payout_sats,stake_sats,precise_floor,0)
   AND precise_10000=expected_mask(payout_sats,stake_sats,precise_floor,10000)
   AND precise_50000=expected_mask(payout_sats,stake_sats,precise_floor,50000)
   AND proposed=CASE (menu_0|menu_10000|menu_50000|precise_0|precise_10000|precise_50000)
       WHEN 1 THEN 'win_candidate' WHEN 2 THEN 'loss_candidate'
       WHEN 4 THEN 'refund_candidate' ELSE 'unresolved' END,false)),
   'Exact floor evidence') FROM r WHERE eligibility='eligible';
SELECT checked(count(*)=0,'Ineligible row gained a payment label') FROM r WHERE eligibility<>'eligible'
  AND (possible IS NOT NULL OR menu_possible<>0 OR precise_possible<>0
       OR proposed IN ('win_candidate','loss_candidate','refund_candidate'));
)SQL";

constexpr char reports[] = R"SQL(
SELECT checked(count(*)=27 AND count(DISTINCT address)=27 AND count(DISTINCT threshold)=27
  AND sum(observed_single_targets)=4830565 AND sum(corrected_n)=4797879
  AND sum(individual_returns)=4828612 AND sum(swept_single_targets)=323,'Address table') FROM m;
SELECT checked(count(*)=18 AND bool_and(n=4828612 AND ok),'Deduction partitions')
FROM (SELECT schedule,rounding_rule,deduction,sum(payments) AS n,
  bool_and(exact_winning_amount+above_winning_amount+below_winning_amount=payments AND
    win_only+loss_only+refund_only+multiple_matches+unmatched=payments) AS ok FROM d GROUP BY ALL);
CREATE VIEW buckets AS SELECT period,strftime(bet_date,'%Y-%m') AS month_utc,dice_address AS address,threshold,
    if(old_win IS NULL,'previously_excluded','retained') AS original_set,count(*) AS n
    FROM r WHERE eligibility='eligible' GROUP BY ALL;
CREATE VIEW counts AS SELECT period,month_utc,address,threshold,original_set,min(payments) AS lo,
       max(payments) AS hi,count(DISTINCT (schedule,rounding_rule,deduction)) AS k,count(*) AS nrows
    FROM d GROUP BY ALL;
SELECT checked(count(*)=0,'Deduction address or month mismatch') FROM counts
  FULL JOIN buckets USING(period,month_utc,address,threshold,original_set)
  WHERE n IS DISTINCT FROM lo OR n IS DISTINCT FROM hi OR k<>18 OR nrows<>18;
SELECT checked(count(*)=0,'Payment totals in classification changes') FROM (
  (SELECT period,threshold,dice_address,original,eligibility,disposition,possible,proposed,
     count(*),sum(stake_sats),sum(payout_sats),sum(retained_after_sweeps),
     count(*) FILTER(independent_win=1), count(*) FILTER(independent_win=0) FROM r GROUP BY ALL)
  EXCEPT ALL FROM c);
SELECT checked(sum(payments)=4830565 AND sum(previous_after_correction)=4797879,
    'Classification coverage') FROM c;
)SQL";

constexpr char validation[] = R"SQL(
SELECT checked(bool_and(roll_wins+roll_losses=reference_n
   AND classified+refunds+unresolved=reference_n
   AND true_wins+true_losses+false_wins+false_losses=classified
   AND (threshold IS NULL)=(address='ALL')),'Reference partition') FROM v;
CREATE VIEW totals AS
   SELECT schedule,rounding_rule,deduction,period,original_set,
     sum(reference_n) AS n,sum(roll_wins) AS w,sum(roll_losses) AS l,sum(classified) AS b,
     sum(true_wins) AS tw,sum(true_losses) AS tl,sum(false_wins) AS fw,sum(false_losses) AS fl,
     sum(refunds) AS rf,sum(unresolved) AS u
   FROM v WHERE address<>'ALL' GROUP BY ALL;
CREATE VIEW aggregate_rows AS SELECT schedule,rounding_rule,deduction,period,original_set,
     reference_n,roll_wins,roll_losses,classified,true_wins,true_losses,false_wins,false_losses,
     refunds,unresolved FROM v WHERE address='ALL';
SELECT checked(count(*)=0,'Reference totals per address') FROM (
   (FROM totals EXCEPT ALL FROM aggregate_rows) UNION ALL (FROM aggregate_rows EXCEPT ALL FROM totals));
SELECT checked(count(*)=41 AND bool_and(reference_n=if(original_set='retained',4650975,21678)),
    'Incomplete roll grid') FROM v WHERE address='ALL';
SELECT checked(sum(proposed IN ('win_candidate','loss_candidate'))=4503185
   AND count(*) FILTER(WHERE proposed IN ('win_candidate','loss_candidate') AND
      (proposed='win_candidate')<>(half_stake_win=1))=0,'Paired comparison') FROM r
WHERE paired_validation;
)SQL";

void check(Database& db, const string& title, const string& sql) {
    db.run(sql);
    std::cout << "PASS  " << title << std::endl;
}

void verify(Database& db) {
    check(db,"Population, linkage and independent rolls",string(tables)+population);
    check(db,"Exclusions and endpoint",exclusions);
    check(db,"Independent integer arithmetic and evidence",arithmetic);
    check(db,"Address, UTC month and transition reports",reports);
    check(db,"Roll denominators and paired comparison",validation);
}

int main() try {
    Database db;
    verify(db);
    return 0;
} catch(const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
