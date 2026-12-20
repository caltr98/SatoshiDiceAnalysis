create view base as from 'cash/base.parquet';
create view single as from 'cash/single-labels.parquet';
create view multi as from 'cash/multi-labels.parquet';
create view payments as from 'cash/payments.parquet';
create view labels as from single union all by name from multi;
create temp table repayments as
select bet_txid,bet_vout,game_id,reimbursement_txid,reimbursement_vout,
      reimbursement_utc::date as r_day,reimbursement_height,reimbursement_sats
from 'audit/history/chain/reimbursements.csv';
create temp table prize_outputs as
select b.bet_txid,b.bet_vout,p.vout as prize_vout,p.ts::date as a_day
from base b join payments p on b.prize_txid=p.tx and p.sats=b.prize_sats and p.h=b.prize_height and p.receiver=b.sender;
select checked(count(*)=1 and countif(r_day=date '2020-06-03' and reimbursement_sats=2698000000 and reimbursement_height=638047)=1,'dated repayment')
from repayments;
-- Compare the original shared-payment assignment only for complete groups with a conserved total.
create temp table alt_groups as
with source_rows as (
select q.bet_txid,q.bet_vout,q.actor,q.settlement_txid,
 q.legacy_net+q.d-coalesce(q.heuristic_sats,0) as allocated,
 if(s.separate_verified,0,s.p) direct_ordinary,
 q.legacy_net is not null and s.b is not null and s.p is not null and s.multi_reserved_sats=0
 and coalesce(s.unexplained_sats,0)=0 and s.f=0 and s.group_balances clean
from base q join single s using(bet_txid,bet_vout) where q.batch_size>1 and q.settlement_txid is not null
)
select actor,settlement_txid from source_rows
group by all having count(*)>1 and bool_and(coalesce(clean,false)) and sum(allocated)=sum(direct_ordinary);

copy (
with composed as (
select b.bet_txid,b.bet_vout,b.h,b.game,b.multi,t.barrier,t.executed,t.y,b.d,t.b,t.p,t.f,
   case when t.executed and not t.candidate_repayment then coalesce(b.reimbursement_sats,0) end as r,
   case when t.executed then coalesce(b.prize_sats,0) end as a,
   t.p-t.b as net,
   t.combined_sats-coalesce(t.unexplained_sats,0)+r+a-b.d as cash_net,
   case when g.actor is not null
     then b.legacy_net+b.d-coalesce(b.heuristic_sats,0)+if(t.separate_verified,t.p,0)-t.b
     else net end as alt_net,
   b.m_num,b.m_den,(b.prob_lo+b.prob_hi)/2 as prob,b.prob_lo,b.prob_hi,
   0::bigint as fee,0::bigint as loss_floor,0::double as loss_rate,
   case when t.b is not null then (t.b::hugeint*b.m_num//b.m_den)::bigint end as sched_win,
   case when t.b is not null then 0::bigint end as sched_loss,
   coalesce(t.sep_txid,t.settlement_txid) payout_txid,
   coalesce(t.sep_height,t.settlement_height,b.settlement_height)::integer payout_height,
   b.reimbursement_height,b.era,t.status,t.money_status,
   coalesce(b.event_id,'BCH:'||b.bet_txid||':'||b.bet_vout) as event_id,
   b.actor,b.sender,b.block_time,b.recorded,b.game_id,b.roll,b.operator_win,
   b.effective_threshold,b.rule_status,b.disposition,b.ledger_win,b.legacy_net,b.legacy_revised,
   t.settlement_txid,coalesce(t.settlement_height,b.settlement_height)::integer settlement_height,
   greatest(coalesce(t.settlement_height,b.settlement_height),t.sep_height)::integer as funding_height,
   t.payment_vout,t.separate_verified,t.sep_operator,t.separate_status,
   b.heuristic_txid,b.heuristic_vout,b.heuristic_height,b.heuristic_sats,
   b.reimbursement_txid,b.reimbursement_vout,rp.r_day,
   b.prize_txid,pa.prize_vout,b.prize_height,pa.a_day,
   t.combined_sats,t.unexplained_sats,t.combined_sats+r+a-b.d observed_net,
   t.alternatives,t.was_multi_payment,t.multi_reserved_sats,t.candidate_repayment,
   t.group_balances,g.actor is not null as alternative_applied,
   coalesce(t.competing_payee,false) as competing_payee,coalesce(t.competing_actor,false) as competing_actor,
   coalesce(t.shares_unverified,false) as shares_unverified,
   b.target_outputs,b.batch_size,b.cached_status,b.evidence_status,b.payout_txid_claim,
   b.overmax,b.reported_bet_sats,b.reported_regular_sats,b.reported_refund_sats,
   b.d-t.b as excess_sats,b.d-t.b-t.f-r as remaining_sats
from base b join labels t using(bet_txid,bet_vout)
left join repayments rp using(bet_txid,bet_vout,game_id,reimbursement_txid,reimbursement_vout,reimbursement_height,reimbursement_sats)
left join prize_outputs pa using(bet_txid,bet_vout)
left join alt_groups g on b.actor=g.actor and t.settlement_txid=g.settlement_txid and not b.multi
)
select * from composed order by h,bet_txid,bet_vout
) to 'cash/BCH-candidate.parquet' (format parquet,compression zstd);
select count(*) records,countif(executed) executed_games,count(y) outcomes,count(b) stakes,count(net) results,count(cash_net) money
from 'cash/BCH-candidate.parquet';
