-- A payment can give a unique binary result across several rate schedules.
-- Never use its amount to select a clock, gross multiplier, date, or secret.
CREATE TEMP VIEW classified AS
SELECT l.*, t.m_num,t.m_den,t.fee,t.minimum AS loss_floor,t.loss_rate,t.floating,
 amount_won(sent,t.floating,t.fee) sched_win,amount_lost(sent,t.loss_rate,t.fee,t.minimum) sched_loss,
 (sent::HUGEINT*t.m_num//t.m_den)::BIGINT AS gross_floor,
 (individual_sats+t.fee>=gross_floor) AS diagnostic_lower_bound,
 (individual_sats*2>sent) AS diagnostic_half,
 CASE WHEN w_mask=4 THEN amount_won(sent,if(threshold=1,64000.0::DOUBLE,
  ((1.0::DOUBLE-0.015::DOUBLE)-0.01::DOUBLE*(1.0-threshold/65536.0))/(threshold/65536.0)),50000) END btc3_win,
 CASE WHEN w_mask=4 THEN amount_lost(sent,0.01::DOUBLE,50000,1) END btc3_loss,
 CASE WHEN linkage='consolidation' THEN 'consolidation'
      WHEN NOT in_window THEN 'outside_window'
      WHEN sent=0 THEN 'zero_value'
      WHEN unavailable THEN 'unavailable'
      WHEN outside_snapshot THEN 'outside_captured_limits'
      WHEN below_increased_minimum AND payment_win IS NOT NULL THEN 'below_minimum_floor_collision'
      WHEN below_increased_minimum THEN 'below_minimum'
      WHEN NOT direct THEN amount_status
      WHEN amount_status IN ('ambiguous','refund_like') THEN amount_status
      WHEN payment_win IS NULL THEN 'unresolved'
      WHEN roll_conflict THEN 'roll_disagreement'
      WHEN independent_win IS NOT NULL THEN 'payment_and_roll'
      ELSE 'payment_only' END AS status,
 status IN ('payment_and_roll','payment_only','roll_disagreement') AS executed,
 status IN ('payment_and_roll','payment_only','roll_disagreement') AS decided,
 executed OR status IN ('unresolved','indirect_attribution','unspent','ambiguous','refund_like') AS barrier
FROM labelled l LEFT JOIN terms t ON l.threshold=t.t AND l.w_mask=t.mask;
COPY (
 SELECT bet_txid,bet_vout,bet_height h,address game,n_target>1 AS multi,barrier,executed,
 if(decided,payment_win,NULL) AS y, sent::BIGINT d,if(executed,sent,NULL)::BIGINT b,
 if(executed,individual_sats,NULL)::BIGINT p,if(executed,0,NULL)::BIGINT f,
 if(executed,0,NULL)::BIGINT r,if(executed,0,NULL)::BIGINT a,
 (p-b)::BIGINT AS net,net AS cash_net,net AS alt_net,
 m_num,m_den,threshold/65536.0 AS prob,prob AS prob_lo,prob AS prob_hi,fee,loss_floor,loss_rate,sched_win,sched_loss,
 if(direct,spend_hash,NULL) AS payout_txid,if(direct,spend_height,NULL) AS payout_height,
 NULL::BIGINT AS reimbursement_height,coalesce(primary_rule,primary_support,'unknown') AS era,status,
 if(executed,'direct','unresolved') AS money_status,event_id,
 chain_date,spend_date,cohort,linkage,amount_status,threshold,in_window,n_target,discovery,
 payment_win,independent_win,roll_status,individual_sats,archive_sats,roll_conflict,
 win_mask,loss_mask,refund_mask,supported_mask,primary_rule,primary_support,primary_match,
 secondary_rule,secondary_support,secondary_match,on_original_clock,w_mask,s_mask,
 gross_floor,diagnostic_lower_bound,diagnostic_half,btc3_win,btc3_loss,
 old_id,old_y,old_net,old_m,old_actor,old_stake,unavailable,outside_snapshot,below_increased_minimum
 FROM classified ORDER BY bet_height,chain_id_num,bet_vout
) TO 'ledger/BTC.parquet' (COMPRESSION ZSTD);