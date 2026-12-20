-- Address and menu evidence is keyed by deposit outpoint. Keep unknown games in scope.
create temp table funding_nodes as from bet_input;
select checked(count(*)=4504944 and count(distinct(bet_txid,bet_vout))=4504944 and count(raw_node)=4504944,'first spenders') from funding_nodes;
select checked(count(*)=4504944 and count(distinct(bet_txid,bet_vout))=4504944 and count(actor_cluster_id)=4504944,'actor coverage') from b;
select checked(count(*)=1748141 and count(distinct bet_txid)=1748141,'single transaction census') from lc;
select checked(count(*)=1743861 and count(distinct event_id)=1743861,'draft BCH events') from r0;

copy (
with draft as (
  select c.bet_txid,c.bet_vout,c.actor_cluster_id as draft_actor,
    c.event_id,c.payout_sats as actor_sats,c.settlement_output_count as nout,c.payout_output_count as actor_outputs,c.spender_count,
    w.outcome_resolution_status as decision,w.rule_regime as old_era,w.win_probability_low as lo,w.win_probability_high as hi,
    d.net as legacy_net,d.revised as legacy_revised,s.out_index as heuristic_vout
  from lc c left join w using(bet_txid,bet_vout,event_id)
  left join r0 d using(bet_txid,bet_vout,event_id) left join sp s using(bet_txid,event_id)
), joined as (
  select l.bet_txid,l.bet_vout,l.block_height::integer h,l.block_time,l.address as game, l.target_outputs>1 multi,
    l.target_outputs,l.sent_sats as d,l.disposition,l.ledger_win,l.batch_size,
    coalesce(l.regime,draft.old_era) as era,l.rule_threshold,l.operator_threshold,l.rule_status,
    if(l.recorded,l.operator_threshold,l.rule_threshold) as effective_threshold,
    coalesce(effective_threshold/65536.0,draft.lo) prob_lo, coalesce(effective_threshold/65536.0,draft.hi) prob_hi,
    (l.multiplier*100)::bigint m_num,100::bigint m_den,
    l.game_id,l.cached_status,l.evidence_status,l.recorded,l.operator_win,l.roll,l.operator_error,
    l.played_sats,l.regular_payout_sats,l.claimed_total_sats,l.excess_returned_sats,l.overmax,
    l.reported_bet_sats,l.reported_regular_sats,l.reported_refund_sats,
    l.payout_txid_claim,l.settlement_txid,l.settlement_block_height as settlement_height,
    l.direct_sats,l.separate_txid heuristic_txid,l.separate_height heuristic_height,l.separate_sats heuristic_sats,
    l.prize_txid,l.prize_sats,l.prize_height,l.reimbursement_txid,l.reimbursement_vout,l.reimbursement_height,l.reimbursement_sats,
    b.actor_cluster_id as actor,raw_node as sender, draft.* exclude(bet_txid,bet_vout,lo,hi,old_era),
    (m_num::hugeint*l.sent_sats//m_den)::bigint as submitted_win,
    (m_num::hugeint*coalesce(l.played_sats,l.sent_sats)//m_den)::bigint as standard_win
  from l join b using(bet_txid,bet_vout) join funding_nodes using(bet_txid,bet_vout)
  left join draft using(bet_txid,bet_vout)
)
select * from joined
) to 'cash/base.parquet' (format parquet,compression zstd);

select checked(count(*)=4504944 and count(distinct (bet_txid,bet_vout))=4504944 and
 countif(legacy_net is not null)=1743861 and countif(recorded)=2638840 and countif(multi and recorded)=2614389
 and countif(not multi and (draft_actor is distinct from actor or event_id is null))=0
 and countif(prob_lo is null or prob_hi is null or prob_lo>prob_hi or m_num<=m_den or m_num is null)=0
 and countif(prob_lo<>prob_hi)=2 and countif(h=578470 and rule_status='exact_event_override')=85
 and countif(recorded and (operator_win is distinct from (roll<operator_threshold) or played_sats>d or played_sats<=0))=0,'all design fields and keys')
from 'cash/base.parquet';
