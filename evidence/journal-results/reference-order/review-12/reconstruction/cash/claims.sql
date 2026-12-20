-- Match the operator-indicated player to the actual recipient and also to the deposit's first input.
create view base as from 'cash/base.parquet';
create view p as from 'audit/history/chain/bch-payment-proof.parquet';
create view c as from 'audit/history/chain/bch-output-claims.parquet';
create temp table x as
select c.bet_txid,c.bet_vout,b.actor,b.sender,c.game_id,c.candidate_txid tx,c.payment_vout vout,
       c.claimed_total_sats sats,c.single_keys,c.unvalidated_members,c.overlap_check,c.complete_address,
       c.cash=b.sender first_input_matches,b.payout_txid_claim=c.candidate_txid named_txid,
       b.submitted_win, b.h,b.recorded
from c join base b using(bet_txid,bet_vout);
select checked(count(*)=427509 and count(distinct(tx,vout))=427509 and bool_and(first_input_matches) and bool_and(complete_address)
 and countif(single_keys>0)=34872 and countif(unvalidated_members>0 and single_keys=0)=559 and bool_and(recorded),
 'covered multi claims are unique and pay the first input recipient') from x;

-- Allow for an unrecorded game that also appears in the spending transaction.
create temp table uncertain as
with payments as (
 select bet_txid,bet_vout,spend_hash tx from p where not recorded
 union select bet_txid,bet_vout,candidate_txid from p where not recorded and candidate_txid is distinct from spend_hash
)
select x.bet_txid,x.bet_vout,count(*) other_unvalidated,countif(u.actor=x.actor) same_owner,
       countif(u.sender=x.sender) same_recipient,countif(u.sender=x.sender and u.submitted_win=x.sats) same_prediction,
       countif(u.sender=x.sender and u.reported_regular_sats+coalesce(u.reported_refund_sats,0)=x.sats) same_report
from x join payments u0 using(tx) join base u on u.bet_txid=u0.bet_txid and u.bet_vout=u0.bet_vout
where x.unvalidated_members>0 group by all;

-- The prior ledger used actor-wide totals. An actor can have both kinds of wager in the same spend.
create temp table mixed as
select x.bet_txid,x.bet_vout,count(*) other_singles,countif(u.actor=x.actor) same_owner_single,
       countif(u.sender=x.sender) same_recipient_single,
       countif(u.sender=x.sender and u.submitted_win=x.sats) same_prediction_single,
       countif(u.sender=x.sender and u.recorded and u.claimed_total_sats=x.sats) competing_single_claim,
       countif(u.sender=x.sender and u.actor_sats>0) previous_positive,
       countif(u.sender=x.sender and u.ledger_win) previous_win
from x join base u on u.settlement_txid=x.tx and not u.multi where x.single_keys>0 group by all;
copy (
select x.*,u.* exclude(bet_txid,bet_vout),m.* exclude(bet_txid,bet_vout),
       (coalesce(u.same_prediction,0)>0 or coalesce(u.same_report,0)>0
          or coalesce(m.competing_single_claim,0)>0) competing,
       (coalesce(u.same_recipient,0)>0 or coalesce(m.same_recipient_single,0)>0) same_payee,
       (coalesce(u.same_owner,0)>0 or coalesce(m.same_owner_single,0)>0) same_actor
from x left join uncertain u using(bet_txid,bet_vout) left join mixed m using(bet_txid,bet_vout)
) to 'cash/multi-proof.parquet' (format parquet,compression zstd);
copy (
select overlap_check,count(*) claims,countif(named_txid) names_match,countif(same_actor) common_actor,countif(same_payee) common_player,
  countif(same_recipient>0) same_unknown,countif(same_prediction>0 or same_report>0) competing_unknown,
  countif(same_prediction_single>0) same_amount_single,countif(competing_single_claim>0) competing_single,
  countif(competing) unresolved,sum(sats) sats,sum(sats) filter(not competing) corroborated_sats
from 'cash/multi-proof.parquet' group by all order by all
) to 'qa/BCH-multi-proof.csv' (header);
select checked(count(*)=427509 and countif(unvalidated_members>0 and other_unvalidated is null)=0
 and countif(single_keys>0 and other_singles is null)=0,'shared membership coverage') from 'cash/multi-proof.parquet';
