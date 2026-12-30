CREATE TABLE disclosed AS
SELECT date AS day,secret_key FROM read_csv('keys.csv',header=true,auto_detect=false,null_padding=true,
 nullstr='NULL',columns={'date':'DATE','secret_key':'VARCHAR','position_key':'VARCHAR'});
CREATE TABLE verified AS
SELECT a.day,a.secret_key FROM disclosed a JOIN 'history/protocol/commitments.csv' b USING(day)
 WHERE b.position_hash IS NULL AND sha256(a.secret_key)=b.commitment;
SELECT checked(count(*)=793 AND count(DISTINCT day)=793,'disclosure commitments on Satoshi') FROM verified;

CREATE TABLE examples AS SELECT * FROM (VALUES
 ('51580fb0aa1ede0a1644df4bfa6a8a0e88dbe1e45a1157a2f31235b5d4d33dc7',35947,2884,62681,40313),
 ('8dff48eb3bcf8bf48d721fa3f19250ca52af74cde18bb551edcb2adbf4fbffdc',54474,36298,1278,11248),
 ('ae4b486ed5c06d123ec3b23c9c425726920143c5c4a8c6db59397aa9acc5b8ea',54893,10709,949,18474)
) AS t(tx,unindexed,indexed,prior_hash,prior_idx);
SELECT checked(count(*)=3 AND bool_and(
 roll_native(k.secret_key,tx,-1)=unindexed AND roll_native(k.secret_key,tx,0)=indexed
 AND roll_native(p.secret_key,tx,-1)=prior_hash AND roll_native(p.secret_key,tx,0)=prior_idx
 AND roll_native(NULL,tx,0) IS NULL),'OpenSSL vs BCrypt') FROM examples
 CROSS JOIN verified k CROSS JOIN verified p WHERE k.day='2014-06-19' AND p.day='2014-06-18';

CREATE VIEW input AS FROM 'history/chain/fullchain-stage.parquet';
CREATE MACRO day_roll(d,key_text,tx,idx) AS
 CASE WHEN d<DATE '2014-06-20' THEN roll_native(key_text,tx,if(d<DATE '2013-01-03',-1,idx)::BIGINT) END;
CREATE TABLE random_numbers AS
WITH raw AS (
 SELECT a.chain_id_num,a.bet_vout,a.threshold,a.chain_date,a.chain_date::DATE AS day,
        day_roll(a.chain_date::DATE,k.secret_key,a.bet_txid,a.bet_vout) AS roll,
        day_roll(a.chain_date::DATE-1,p.secret_key,a.bet_txid,a.bet_vout) AS prev_roll
 FROM input a LEFT JOIN verified k ON k.day=a.chain_date::DATE
 LEFT JOIN verified p ON p.day=a.chain_date::DATE-1
)
SELECT chain_id_num,bet_vout,roll,prev_roll,
 CASE WHEN roll IS NULL THEN 'no_secret'
      WHEN hour(chain_date)<>0 THEN 'block_day'
      WHEN prev_roll IS NULL THEN 'previous_missing'
      WHEN (roll<threshold)<>(prev_roll<threshold) THEN 'days_disagree'
      ELSE 'days_agree' END AS roll_status,
 CASE WHEN roll_status IN ('block_day','days_agree') THEN roll<threshold END AS independent_win
FROM raw;

CREATE MACRO alt_bit(mask,supported) AS ((mask&1019) | if(supported,4,0))::USMALLINT;
CREATE MACRO alt_loss(mask) AS alt_bit(mask,(mask&56)>0);
CREATE TEMP TABLE candidates AS
WITH base AS (
 SELECT chain_id_num,bet_vout,threshold,sent,individual_sats,individual_sats+50000 AS adjusted,
 CASE WHEN threshold=1 THEN sent::HUGEINT*64000 ELSE sent::HUGEINT*65536*980 END AS n,
 CASE WHEN threshold=1 THEN 1 ELSE 1000*threshold END AS d,
 trunc(sent*if(threshold=1,64000.::DOUBLE,.980::DOUBLE/(threshold/65536.)))::BIGINT AS gross,
 history_masks(sent,individual_sats,threshold) AS m
 FROM input WHERE sent>0 AND individual_sats>0
)
SELECT chain_id_num,bet_vout,m.wg::USMALLINT AS original_wins,m.ld::USMALLINT AS original_losses,
 alt_bit(m.wf,adjusted=n//d) AS win_floor,alt_bit(m.wb,adjusted>=n//d) AS win_bound,
 alt_bit(m.wn,adjusted=(2*n+d)//(2*d)) AS win_nearest,alt_bit(m.wc,adjusted=(n+d-1)//d) AS win_ceiling,
 alt_bit(m.wg,adjusted=gross) AS win_expanded,alt_bit(m.wa,adjusted=gross) AS win_simple,
 alt_loss(m.lf) AS loss_floor,alt_loss(m.ld) AS loss_trunc,alt_loss(m.ln) AS loss_nearest,
 alt_loss(m.lc) AS loss_ceiling,m.refund::USMALLINT AS refund
FROM base;

CREATE TEMP TABLE timings AS FROM 'history/register/btc-blocks.parquet';
COPY (
 SELECT i.*,n.* EXCLUDE(chain_id_num,bet_vout),m.* EXCLUDE(chain_id_num,bet_vout),
        w.regime AS wager_rule,w.timing_status AS wager_support,w.rule_mask AS wager_mask,
        s.regime AS spend_rule,s.timing_status AS spend_support,s.rule_mask AS spend_mask,
        CASE WHEN i.individual_sats IS NULL THEN i.link_status
             WHEN i.sent<=0 THEN 'nonpositive_stake'
             WHEN m.refund>0 AND (win_expanded|loss_trunc)>0 THEN 'ambiguous'
             WHEN m.refund>0 THEN 'refund_like'
             WHEN win_expanded>0 AND loss_trunc>0 THEN 'ambiguous'
             WHEN win_expanded>0 THEN 'win_match'
             WHEN loss_trunc>0 THEN 'loss_match'
             ELSE 'unexplained' END AS payment_class,
        CASE payment_class WHEN 'win_match' THEN true WHEN 'loss_match' THEN false END AS payment_win,
        ((win_expanded|loss_trunc)&w.rule_mask)=w.rule_mask AS match_wager_clock,
        ((win_expanded|loss_trunc)&s.rule_mask)=s.rule_mask AS match_spend_clock
 FROM input i JOIN random_numbers n USING(chain_id_num,bet_vout)
 LEFT JOIN candidates m USING(chain_id_num,bet_vout)
 LEFT JOIN timings w ON w.time_source='wager' AND w.height=i.bet_height
 LEFT JOIN timings s ON s.time_source='spend' AND s.height=i.spend_height
) TO 'history/chain/fullchain-evidence.parquet' (FORMAT PARQUET);
