-- Matched direct returns only. This table uses the existing first-input and custom-recipient rule.
CREATE VIEW u AS FROM 'history/chain/btc-outpoints.parquet';
CREATE TABLE b AS FROM 'history/register/btc-blocks.parquet';
CREATE TABLE old_labels AS SELECT bet_txid,bet_vout,old_win,original,protocol,hash_only_win,indexed_win
 FROM 'btc-evidence-complete.parquet';
CREATE MACRO hit(bits,mask) AS (bits&mask)=mask;

-- Independent reconstruction of the gross integer numerator and denominator from H2 and H11.
-- Keep the rational calculation in 128-bit integers.
CREATE TABLE terms AS FROM (VALUES
 ('BTC-1',1,0,0,0,1),('BTC-2',2,990,0,0,1),('BTC-3a',4,980,0,50000,1),
 ('BTC-4',8,980,5,50000,1),('BTC-5',16,965,5,50000,1),('BTC-6',32,976,5,50000,1),
 ('BTC-7',64,976,5,0,1),('BTC-8',128,976,5,0,5430),('BTC-9',256,976,5,0,5460),
 ('BTC-10',512,976,5,10000,5460)
) t(rule_id,mask,k,constant_value,fee,min_return);
CREATE MACRO gross_floor(s,t,m,c,a) AS
 CASE WHEN t=1 THEN s::HUGEINT*64000 WHEN m=1 THEN s::HUGEINT*65000//t
 ELSE s::HUGEINT*(c*65536+a*t)//(1000*t) END;

CREATE TEMP TABLE effects AS
 WITH base AS (
  SELECT u.*,l.old_win,l.original,l.protocol,l.hash_only_win,l.indexed_win
  FROM u LEFT JOIN old_labels l USING(bet_txid,bet_vout)
  WHERE u.direct
 )
 SELECT x.*,clock.time_source,clock.rule_id,t.mask,t.fee,t.min_return,
    x.payment_win IS NOT NULL AND t.mask IS NOT NULL AS tested,
    hit(x.win_mask,t.mask) AS win,hit(x.loss_mask,t.mask) AS loss,
    CASE WHEN t.mask IS NOT NULL THEN gross_floor(x.sent,x.threshold,t.mask,t.k,t.constant_value)::BIGINT-t.fee END AS integer_net,
    x.individual_sats-integer_net AS sat_difference,
    sat_difference>=0 AS at_least_floor
 FROM base x CROSS JOIN LATERAL
   (VALUES ('wager',x.wager_rule),('spend',x.spend_rule)) clock(time_source,rule_id)
 LEFT JOIN terms t ON t.rule_id=clock.rule_id;
SELECT checked(count(*)=2*6405223 AND countif(mask IS NULL AND integer_net IS NOT NULL)=0
 AND countif(tested AND time_source='wager' AND (loss OR win) IS DISTINCT FROM matches_wager_rule)=0
 AND countif(tested AND time_source='spend' AND (loss OR win) IS DISTINCT FROM matches_spend_rule)=0,
 'clock arithmetic and linkage') FROM effects;
COPY (
 SELECT time_source,cohort,discovery,threshold,rule_id,sat_difference,count(*) AS payments,
        sum(sent) AS sent_sats,min(sent) AS minimum_sent,max(sent) AS maximum_sent,
        countif(independent_win) AS roll_win,countif(NOT independent_win) AS roll_loss
 FROM effects WHERE tested AND win GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-winning-residuals.csv' (HEADER);

COPY (
 SELECT time_source,cohort,discovery,count(*) AS direct_payments,countif(tested) AS tested,
    countif(tested AND win) AS exact_expanded_win,countif(tested AND loss) AS exact_expanded_loss,
    countif(tested AND win AND sat_difference=-1) AS one_sat_below,
    countif(tested AND win AND sat_difference=0) AS same_as_integer_floor,
    countif(tested AND win AND sat_difference NOT IN (-1,0)) AS other_deviation,
    countif(tested AND at_least_floor AND NOT win) AS additional_by_lower_bound,
    countif(tested AND at_least_floor AND loss) AS losses_above_bound,
    countif(tested AND loss AND individual_sats*2>sent) AS losses_above_half,
    countif(tested AND win AND individual_sats*2<=sent) AS wins_at_or_below_half,
    countif(tested AND win AND individual_sats<=sent) AS wins_at_or_below_stake,
    countif(tested AND win AND independent_win AND sat_difference=-1) AS independent_wins_one_below,
    countif(tested AND win AND NOT independent_win AND sat_difference=-1) AS independent_losses_one_below,
    countif(tested AND win AND independent_win IS NULL AND sat_difference=-1) AS no_roll_one_below
 FROM effects GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-direct-arithmetic.csv' (HEADER);

COPY (
 SELECT time_source,cohort,discovery,bet_txid,bet_vout,bet_height,spend_height,threshold,rule_id,
        sent,individual_sats,integer_net,sat_difference,payment_win,independent_win,old_win,win_mask,loss_mask
 FROM effects WHERE tested AND ((at_least_floor AND NOT win) OR (win AND sat_difference NOT IN (-1,0))
    OR (loss AND individual_sats*2>sent) OR (win AND individual_sats*2<=sent)
    OR (threshold=1 AND win))
 ORDER BY time_source,cohort,bet_height,bet_txid,bet_vout
) TO 'history/qa/btc-direct-examples.csv' (HEADER);
