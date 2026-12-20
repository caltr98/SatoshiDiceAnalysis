create view base as from 'cash/base.parquet';
create view p as from 'audit/history/chain/bch-payment-proof.parquet';
create view x as from 'cash/multi-proof.parquet';
create view z as from 'cash/zero-others.parquet';
copy (
with supported as (
select b.bet_txid,b.bet_vout,b.recorded,b.operator_win,b.played_sats,b.claimed_total_sats,b.excess_returned_sats,b.standard_win,
       p.spend_hash,p.spend_height,p.candidate_txid,p.candidate_height,p.status proof,p.paid_vout,p.matched_sats,
       x.overlap_check,x.competing,x.same_payee,x.same_actor,x.unvalidated_members,
       coalesce(x.tx is not null and not x.competing and p.paid_vout=x.vout and p.candidate_txid=x.tx
         and p.matched_sats=x.sats and b.claimed_total_sats=x.sats,false) payment_ok,
       p.status='unique_separate_output' and payment_ok as sep,
       z.reason zero_reason
from base b join p using(bet_txid,bet_vout)
left join x using(bet_txid,bet_vout) left join z using(bet_txid,bet_vout)
where b.multi
)
select bet_txid,bet_vout,recorded as executed,true as barrier, case when recorded then operator_win end y,
       played_sats as b,case when recorded and not operator_win then 0 when payment_ok then standard_win end as p,
       case when recorded and (payment_ok or excess_returned_sats=0) then excess_returned_sats end as f,
       case when payment_ok or (recorded and claimed_total_sats=0) then claimed_total_sats end as combined_sats,
       case when payment_ok then claimed_total_sats-excess_returned_sats-if(operator_win,standard_win,0)
         when recorded and claimed_total_sats=0 then 0 end as unexplained_sats,
       spend_hash as settlement_txid,spend_height as settlement_height,
       case when sep then candidate_txid end as sep_txid,case when sep then candidate_height end as sep_height,
       sep as separate_verified,sep as sep_operator,case when payment_ok then paid_vout end as payment_vout,
       0::bigint as alternatives,false as was_multi_payment,false as candidate_repayment,false as group_balances,
       0::bigint as multi_reserved_sats,
       if(sep,'operator_link','none') as separate_status,
       case when recorded then 'operator_multi' else 'unresolved_multi' end as status,
       case when not recorded then 'unresolved_deposit'
            when payment_ok then overlap_check
            when claimed_total_sats>0 then proof
            when proof='zero_with_other_return' then zero_reason
            else 'no_player_payment' end as money_status,
       coalesce(same_payee,false) as competing_payee,coalesce(same_actor,false) as competing_actor,
       coalesce(unvalidated_members>0,false) as shares_unverified
from supported
) to 'cash/multi-labels.parquet' (format parquet,compression zstd);
select checked(count(*)=2756803 and countif(executed)=2614389 and countif(y)=425935
 and countif(executed and p is null)=41 and countif(y=false and p<>0)=0
 and countif(f>0 and y=false)=1615 and countif(separate_verified)=1 and countif(payment_vout is not null)=427509,
 'multi-target outcomes, refunds and uniquely named payments')
from 'cash/multi-labels.parquet';
