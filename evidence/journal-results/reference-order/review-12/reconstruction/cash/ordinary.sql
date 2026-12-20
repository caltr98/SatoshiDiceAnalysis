-- Ordinary evidence by one wager, first checking physical output IDs and actor-level totals.
create view base as from 'cash/base.parquet';
create view groups_at_spend as from 'cash/group-totals.parquet';
create view direct as select * from 'cash/direct.parquet' where not reserved;
create view separate as from 'cash/separate.parquet';
create temp table links as
select b.bet_txid,b.bet_vout,b.h,b.sender,b.game_id,b.recorded,b.disposition,b.ledger_win,b.operator_win,
       b.settlement_txid as tx,b.actor,b.claimed_total_sats,b.d,b.submitted_win,b.standard_win,b.heuristic_txid,
       b.cached_status,b.actor_sats,b.nout,b.decision,b.legacy_net,b.legacy_revised,b.played_sats,
       b.regular_payout_sats,b.excess_returned_sats,b.payout_txid_claim,
       s.sep_txid,s.sep_height,s.sep_sats,s.sep_vout,s.sep_operator,
       g.after_amount,g.diverted,g.covered,g.deposits,g.n_after,
       coalesce(s.sep_txid is not null,false) as sep,
       coalesce(b.recorded and b.operator_win and b.payout_txid_claim is null and b.actor_sats=0,false) missing_payment,
       b.heuristic_txid is not null and s.sep_txid is null unresolved_prior,
       coalesce(g.diverted>0 and b.ledger_win and not b.recorded,false) was_multi_payment
from base b left join groups_at_spend g on g.actor=b.actor and g.tx=b.settlement_txid
left join separate s using(bet_txid,bet_vout) where not b.multi;
create temp table implied as
select *,case
   when sep then 0
   when recorded and not missing_payment then claimed_total_sats
   when cached_status='amount_conflict' then null
   when disposition='accepted' and not was_multi_payment and not unresolved_prior then
       if(ledger_win,standard_win,0)
   when disposition='exclude_below_documented_minimum' or cached_status='reported_error' then 0
end as stated_sats
from links;
create temp table assigned as
select *,sum(stated_sats) over g as proposed,
       count(*) over g as observed_members,countif(stated_sats is null) over g as unknown_count,
       countif(stated_sats>0) over g as positive_count,
       countif(stated_sats>0) over(partition by actor,tx,stated_sats) as repeated_amount,
       countif(stated_sats>0) over(partition by sender,tx,stated_sats) as repeated_player
from implied window g as (partition by actor,tx);
create temp table physical as
select a.bet_txid,a.bet_vout,count(*) positive_outputs,
       countif(d.sats=a.stated_sats) amount_outputs,
       countif(d.sats=a.stated_sats and d.receiver=a.sender) identified_outputs,
       min(d.vout) filter(d.sats=a.stated_sats) amount_vout,
       min(d.vout) filter(d.sats=a.stated_sats and d.receiver=a.sender) receiver_vout,
       min(d.vout) as first_vout, countif(d.receiver=a.sender) known_sender
from assigned a join direct d using(tx,actor) group by 1,2;
create temp table reviewed as
select a.*,f.* exclude(bet_txid,bet_vout),
       (a.proposed=a.after_amount and a.unknown_count=0 and a.covered and a.observed_members=a.deposits) group_balances,
       (a.repeated_amount=1 and f.amount_outputs=1 and a.covered) key_unique,
       (a.repeated_player=1 and f.identified_outputs=1 and a.covered) by_player
from assigned a left join physical f using(bet_txid,bet_vout);
