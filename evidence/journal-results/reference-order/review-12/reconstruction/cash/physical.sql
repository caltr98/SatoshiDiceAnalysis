-- Merge exact outpoints, never gross actor totals. The July file fills historical heights
-- not present in the frozen raw shards. Both representations must agree where they overlap.
create view base as from 'cash/base.parquet';
create view requested as from 'cash/requested.parquet';
create view physical as from 'cash/archive/*.parquet';
create view remapped as from 'cash/remapped.parquet';
create view multi as from 'cash/multi-proof.parquet';
create temp table inputs as select sender,count(distinct actor) owners,min(actor) actor from base group by 1;
select checked(countif(owners<>1)=0,'a first input must have one actor') from inputs;
select checked(count(*)=count(distinct tx) and countif(h not between 478559 and 980113)=0,'one chain transaction per key') from physical;
create temp table actual as
select t.tx,t.h,t.ts,t.payer,t.nin,t.parent,t.parent_vout,u.v.vout vout,u.v.sats sats,u.v.receiver receiver
from physical t,unnest(t.paid) u(v);
select checked(count(*)=count(distinct(tx,vout)) and countif(vout<0 or sats<0)=0,'raw payment output keys') from actual;
select checked(countif(a.h<>b.h or a.sats<>b.sats)=0,'old and refreshed vouts agree')
from actual a join remapped b using(tx,vout);
copy (
select tx,vout,coalesce(a.h,b.h)::integer as h,a.ts,a.payer,a.nin,a.parent,a.parent_vout,
  a.receiver,coalesce(a.sats,b.sats) sats,coalesce(i.actor,b.actor) actor,
  a.tx is not null raw_receipt,b.tx is not null previous_receipt,b.actor old_owner,
  i.actor direct_owner,m.bet_txid as multi_bet_txid,m.bet_vout as multi_bet_vout,m.sats as multi_amount
from actual a full join remapped b using(tx,vout)
left join inputs i on i.sender=a.receiver left join multi m using(tx,vout)
) to 'cash/payments.parquet' (format parquet,compression zstd);
create view pay as from 'cash/payments.parquet';
-- Distinct historical graph versions can disagree. A mismatch is admissible only if the
-- physical payee is exactly the first input of one current candidate for that spend,
-- with the same current actor and one receipt of the verified amount. Do not reuse the old label.
copy (
 select p.tx,p.vout,p.h,p.receiver,p.old_owner,p.direct_owner,p.sats,count(*) as candidates,
   countif(b.sender=p.receiver and b.actor=p.direct_owner and b.actor_sats=p.sats
        and b.actor_outputs=1 and b.standard_win=p.sats) as verified_candidates
 from pay p left join base b on b.settlement_txid=p.tx and not b.multi
 where p.old_owner<>p.direct_owner group by all
) to 'qa/BCH-owner-conflicts.csv' (header);
select checked(count(*)=(select countif(old_owner<>direct_owner) from pay)
 and countif(candidates<>1 or verified_candidates<>1)=0,'unresolved old and current owner conflicts')
from 'qa/BCH-owner-conflicts.csv';
select checked(count(*)=count(distinct(tx,vout)) and countif(sats<>multi_amount)=0 and
 countif(old_owner<>direct_owner and actor is distinct from direct_owner)=0,
 'agreement by verified player, assigned amount and output identity') from pay;
copy (
select case when h<=845676 then '478559 to 845676' when h<=961239 then '845677 to 961239' else '961240 to 980113' end period,
 raw_receipt,previous_receipt,count(distinct tx) transfers,count(*) outputs,countif(multi_bet_txid is not null) multi_reserved,
 countif(old_owner<>direct_owner) owner_conflicts,countif(actor is null) unassigned
from pay group by all order by all
) to 'qa/BCH-payment-source.csv' (header);

-- Project ordinary payments to the candidate spender's actor, and debit multi claims before single matching.
create temp table singles as
select settlement_txid tx,actor,count(*) deposits,min(actor_sats) legacy,max(actor_sats) max_legacy,
  min(actor_outputs) nout,max(actor_outputs) max_out,max(settlement_height) as block_h
from base where not multi and settlement_txid is not null group by 1,2;
select checked(countif(legacy<>max_legacy or nout<>max_out)=0,'the repeated legacy amount is a single group total') from singles;
copy (
select p.tx,p.vout,p.h,p.sats,p.actor,p.receiver,p.multi_bet_txid is not null as reserved,s.deposits,
 p.raw_receipt,p.previous_receipt,s.legacy,s.nout
from pay p join singles s using(tx,actor) where p.sats>0
) to 'cash/direct.parquet' (format parquet,compression zstd);
copy (
with sums as (
 select tx,actor,count(*) n,sum(sats)::bigint observed,sum(if(reserved,sats,0))::bigint diverted,
    countif(not reserved) n_after,sum(if(reserved,0,sats))::bigint after_amount
 from 'cash/direct.parquet' group by 1,2
)
select s.tx,s.actor,s.deposits,s.legacy,s.nout,s.block_h, coalesce(observed,0) observed,
       coalesce(n,0) n,coalesce(diverted,0) diverted,coalesce(n_after,0) n_after,
       coalesce(after_amount,0) after_amount, s.legacy=coalesce(observed,0) and s.nout=coalesce(n,0) covered
from singles s left join sums using(tx,actor)
) to 'cash/group-totals.parquet' (format parquet,compression zstd);
copy (
select g.block_h<=845676 early,g.block_h>961239 late,g.covered,g.diverted>0 shared_with_multi,
    b.disposition,b.recorded,count(*) n,countif(b.ledger_win) r0_wins,sum(b.d) d
from 'cash/group-totals.parquet' g join base b on g.tx=b.settlement_txid and g.actor=b.actor and not b.multi
group by all order by all
) to 'qa/BCH-direct-coverage.csv' (header);
select count(*) records, countif(not covered) unmatched,countif(diverted>0) sharing_actor
from 'cash/group-totals.parquet';
