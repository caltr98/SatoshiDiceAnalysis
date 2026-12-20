-- Count only positive, assigned prizes with a physical payment output.
create view ledger as from 'ledger/BCH.parquet';
create view events as from 'ledger/BCH-events.parquet';
create view original as from 'reference_run/reference/BCH.parquet';
create temp table horizon as
select 980113 as tip, max(payout_height-h) as delay_blocks
from ledger where executed and y and p>0
 and payment_vout is not null and payout_txid is not null and payout_height<=980113;
select checked(delay_blocks>0 and tip>delay_blocks,'delay coverage') from horizon;

create temp table withdrawn as
select e.id,e.actor,e.h,e.pos,e.bet_vout
from ledger l join events e using(bet_txid,bet_vout) cross join horizon
where l.executed and not l.recorded and case '@TEST@'
    when 'without_recovered' then l.multi and l.y and l.status='blockchain_win'
         and l.money_status='verified_chain_return'
    when 'censored' then not l.multi and not l.y and l.status='blockchain_loss'
         and tip-l.h<delay_blocks
end;
select checked(count(distinct id)=count(*) and count(*)>0 and
 ('@TEST@'<>'without_recovered' or count(*)=14507),'withdrawn inputs') from withdrawn;
copy withdrawn to 'withdrawn.parquet' (compression zstd);

-- Keep the original ranks unchanged, even if an entire transaction disappears.
create temp table bets as from original anti join withdrawn using(id);
select checked(count(*)=(select count(*) from original)-
 (select count(*) from original semi join withdrawn using(id))
 and count(*)=count(distinct id),'input counts') from bets;
copy bets to '@P@.parquet' (compression zstd);
copy (select actor,seq,id,vout,g,b,n,d,y from bets order by actor,seq,vout)
 to '@P@.txt' (delimiter ' ',header false);
copy (
with affected as (
 select count(*) as removed_outputs,count(distinct actor) as affected_players,
 count(distinct(h,pos)) as affected_transactions,min(h) first_block,max(h) last_block from withdrawn
), remaining as (
 select count(*) as retained_siblings,count(distinct(h,pos)) as tx_with_eligible_siblings
 from bets semi join withdrawn using(h,pos)
)
select '@TEST@' as variant,*, (select count(*) from original)-(select count(*) from bets) removed_inputs
from horizon cross join affected cross join remaining
) to 'results/reference-BCH-removed.csv' (header);
