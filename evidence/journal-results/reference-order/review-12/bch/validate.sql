-- Run from validation/review-12/bch. All predictions precede the join to game records.
set threads=2;
set memory_limit='4GB';
set preserve_insertion_order=false;
create macro check_ok(x) as if(x,true,error('BCH evidence check failed'));
create view deposits as select bet_txid, bet_vout, block_height h, year(bet_date) yr,
 dice_address, stake_sats d, payout_txid tx, settlement_block_height sh, spender_count,
 settlement_output_count, same_actor_settlement_bets batch, payout_sats paid,
 payout_output_count, actor_cluster_id actor
from '../../sd-history-rebuild-980113/input/bch-legacy-wager-candidates.parquet';
create view senders as select bet_txid,bet_vout,raw_node as sender
from '../../sd-history-rebuild-980113/input/bch_inputs/*.parquet' where input_index=0;
create view menus as select address, cashaddr,valid_from_height lo,valid_to_height hi,
 cast(multiplier_decimal as decimal(10,2)) multiplier
from '../../sd-history-rebuild-980113/audit/history/bch/bch-epochs.csv';
create temp table offers as
select d.*,s.sender, (d.d::hugeint * cast(m.multiplier*100 as bigint)//100)::bigint prize
from deposits d join senders s using(bet_txid,bet_vout)
left join menus m on d.dice_address=m.address and d.h>=m.lo and (m.hi is null or d.h<m.hi);
select check_ok(count(*)=1748141 and count(distinct bet_txid)=count(*) and count(sender)=count(*)) from offers;

-- Restrict raw outputs to independently identifiable house inputs and ordinary spends.
-- Avoid attributing an output of a transaction that paid several bets to any single bet.
create view raw as select tx,h,payer,paid from '../../sd-history-rebuild-980113/cash/archive/*.parquet';
create temp table spends as select tx,count(*) spend_count,max(h) height,max(len(paid)) n
from raw semi join offers using(tx) group by tx;
create temp table direct as
select t.tx,o.receiver, count(*) n,sum(o.sats) sats
from (select tx,unnest(paid) o from raw semi join spends using(tx)) t
group by t.tx,o.receiver;
create temp table future_receipts as
select o.receiver,o.sats,max(h) last_h from (
 select h,unnest(paid) o from raw semi join menus m on payer=m.cashaddr
 anti join spends using(tx)
) group by o.receiver,o.sats;
-- A later compatible receipt only triggers abstention. Never attach a prize by amount alone.
create temp table blind as
select a.bet_txid,a.bet_vout,a.yr,a.d,a.h,a.sh,a.batch,a.paid,a.prize,
 case when a.spender_count is distinct from 1 or a.tx is null or a.sh is null
       or a.sh<a.h or a.sh>980113 or a.settlement_output_count=0 then 'missing_spend'
      when s.spend_count is distinct from 1 or s.height is distinct from a.sh
       or s.n is distinct from a.settlement_output_count then 'missing_outputs'
      when a.paid=0 and coalesce(r.sats,0)=0 and a.prize is null then 'unknown_menu'
      when a.paid=0 and coalesce(r.sats,0)=0 and f.last_h>=a.h then 'possible_separate'
      when a.paid=0 and coalesce(r.sats,0)=0 then 'loss'
      when a.batch=1 and r.n=1 and r.sats=a.paid and a.paid>a.d then 'win'
      else 'ambiguous_return' end prediction
from offers a left join spends s using(tx)
left join direct r on a.tx=r.tx and a.sender=r.receiver
left join future_receipts f on a.sender=f.receiver and a.prize=f.sats;
select check_ok(count(*)=1748141 and count(distinct bet_txid)=count(*)) from blind;

-- Unmask only here. The recorded outcome is the benchmark, including recorded losses
-- with no spend. The absence of a game record is never an outcome label.
create view ledger as from '../../bet-matching/ledger/BCH.parquet';
select check_ok(count(*)=4504944 and count(distinct (bet_txid,bet_vout))=count(*)
 and countif(recorded and operator_win is distinct from y)=0) from ledger;
create temp table tested as
select a.*,b.recorded,b.operator_win,b.y,b.executed,b.status,b.money_status,b.separate_verified,
 b.disposition,b.separate_status,b.ledger_win,b.group_balances,b.payout_height
from blind a join ledger b using(bet_txid,bet_vout) where not b.multi;
select check_ok(count(*)=1748141 and countif(recorded)=24451 and countif(status='blockchain_loss')=1084670) from tested;
copy (select yr,recorded,operator_win,prediction,count(*) outputs
 from tested group by all order by all) to 'results/blind.csv' (header);
copy (select yr, count(*) games,countif(operator_win) wins,countif(not operator_win) losses,
 countif(prediction='win' and operator_win) correct_win,countif(prediction='loss' and not operator_win) correct_loss,
 countif(prediction='loss' and operator_win) false_loss,countif(prediction='win' and not operator_win) false_win,
 countif(prediction not in ('win','loss')) abstentions
 from tested where recorded group by grouping sets ((yr),()) order by yr) to 'results/validation.csv' (header);
copy (select prediction,status,money_status,separate_status,recorded,y,count(*) outputs
 from tested group by all order by all) to 'results/comparison.csv' (header);
copy (select multi,recorded,executed,y,status,money_status,count(*) outputs
 from ledger group by all order by all) to 'results/census.csv' (header);
copy (select prediction,batch>1 bundled,disposition,ledger_win,separate_status,money_status,paid=0 zero_return,
 count(*) outputs,countif(sh is null or sh<h) bad_spend
 from tested where status='blockchain_loss' group by all order by all) to 'results/inferred.csv' (header);
copy (select recorded,sep_operator,separate_status,payout_height-h delay_blocks,count(*) games,
 countif(payment_vout is not null) with_outpoint
 from ledger where separate_verified group by all order by all) to 'results/delays.csv' (header);
select * from 'results/validation.csv';
