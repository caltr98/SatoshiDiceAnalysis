-- The additional May schedule occupies bit 4 in the integrated audit.
-- Original BTC-3 is an explicitly separate counterfactual.
CREATE TEMP TABLE rates AS FROM (VALUES
 (1,0,0,0,1,0.0::DOUBLE),(2,990,0,0,1,0.010::DOUBLE),
 (4,980,0,50000,1,0.020::DOUBLE),(8,980,5,50000,1,0.015::DOUBLE),
 (16,965,5,50000,1,0.030::DOUBLE),(32,976,5,50000,1,0.019::DOUBLE),
 (64,976,5,0,1,0.019::DOUBLE),(128,976,5,0,5430,0.019::DOUBLE),
 (256,976,5,0,5460,0.019::DOUBLE),(512,976,5,10000,5460,0.019::DOUBLE),
 (448,976,5,0,NULL,0.019::DOUBLE)
) AS t(mask,k,constant_value,fee,minimum,house_edge);
CREATE TEMP TABLE terms AS
WITH terms0 AS (
 SELECT mask,threshold AS t, threshold/65536.0 AS prob,
  CASE WHEN t=1 THEN 64000 WHEN mask=1 THEN 65000 ELSE k*65536+constant_value*t END::BIGINT AS num,
  CASE WHEN t=1 THEN 1 WHEN mask=1 THEN t ELSE 1000*t END::BIGINT AS den,
  CASE WHEN t=1 THEN 64000.0::DOUBLE WHEN mask=1 THEN 65000.0/t
   WHEN mask=4 THEN 0.980::DOUBLE/prob
   ELSE ((1.0::DOUBLE-house_edge)-(constant_value/1000.0)*(1.0::DOUBLE-prob))/prob END AS floating,
  if(mask=1 OR (mask=2 AND t=1),268.0/65536.0,0.005::DOUBLE) AS loss_rate,fee,minimum
 FROM rates CROSS JOIN (SELECT DISTINCT threshold FROM u)
)
SELECT mask,t,num//gcd(num,den) AS m_num,den//gcd(num,den) AS m_den,floating,loss_rate,fee,minimum
FROM terms0;
CREATE MACRO amount_won(b,q,f) AS trunc(b::DOUBLE*q)::BIGINT-f;
CREATE MACRO amount_lost(b,q,f,floor_amt) AS
 IF(floor_amt IS NULL,NULL,greatest(floor_amt,trunc(b::DOUBLE*q)::BIGINT-f));
CREATE VIEW menu AS SELECT threshold,observed_at::DATE AS dt,min_sats,max_sats
 FROM 'audit/history/limits/snapshots.csv' WHERE source_type='archived_menu';
CREATE VIEW early AS SELECT bet_txid, bet_vout, id old_id, y::BOOLEAN old_y, net old_net, event_id,
 m AS old_m,actor AS old_actor, b AS old_stake
 FROM 'R0/output/BTC-events.parquet';
CREATE VIEW labelled AS
SELECT u.*,w.rule_mask AS w_mask, w.regime AS primary_rule,w.timing_status AS primary_support,
 w.in_register AS on_original_clock, s.rule_mask AS s_mask,s.regime AS secondary_rule,
 s.timing_status AS secondary_support, if(payment_win,win_mask,loss_mask) AS supported_mask,
 if(w_mask=2 AND u.threshold=1 AND NOT payment_win,1,w_mask) AS effective_loss_mask,
 CASE WHEN payment_win IS NOT NULL AND w_mask IS NOT NULL THEN
  (supported_mask & effective_loss_mask)<>0 END AS primary_match,
 CASE WHEN payment_win IS NOT NULL AND s_mask IS NOT NULL THEN
  (supported_mask & if(s_mask=2 AND u.threshold=1 AND NOT payment_win,1,s_mask))<>0 END AS secondary_match,
 (chain_date::DATE>=DATE '2012-04-21' AND bet_height<=414702) AS in_window,
 if(w_mask=16 AND u.threshold=64000,true,false) AS unavailable,
 (u.bet_height>=210545 AND sent<1000000) AS below_increased_minimum,
 coalesce(sent<min_sats OR sent>max_sats,false) AS outside_snapshot,
 (independent_win<>payment_win) AS roll_conflict,
 old_id,old_y,old_net,event_id,old_m,old_actor,old_stake
FROM u LEFT JOIN clocks w ON w.time_source='wager' AND w.height=u.bet_height
 LEFT JOIN clocks s ON s.time_source='spend' AND s.height=u.spend_height
 LEFT JOIN menu c ON u.threshold=c.threshold AND u.chain_date::DATE=c.dt
 LEFT JOIN early e USING (bet_txid,bet_vout);
