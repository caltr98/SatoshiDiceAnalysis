-- Reconstruct the ledger bridge independently, with raw bet keys and physical payments.
create view prior as from '../previous/ledger/BCH.parquet';
create view final as from '../ledger/BCH.parquet';
create temp table documented as select distinct bet_txid,bet_vout from '../cash/withheld41.parquet';
create temp table wins as select b.bet_txid,b.bet_vout,b.recorded,b.operator_win,b.executed,b.y,b.b,b.p,b.net,
 b.cash_net,b.observed_net,b.status,b.money_status,b.payout_txid,b.payment_vout,b.payment_vout is null no_key,
 b.d,b.sender,b.actor,b.settlement_txid,b.settlement_height,b.submitted_win
 from (select f.*,cash.submitted_win from final f join '../cash/base.parquet' cash using(bet_txid,bet_vout)
 where f.money_status in ('unsplit_chain_return','verified_chain_return') or exists
 (select 1 from documented d where d.bet_txid=f.bet_txid and d.bet_vout=f.bet_vout)) b;
select recorded,money_status,count(*),count(p),sum(p),sum(net),sum(cash_net),sum(observed_net) from wins group by all;
select checked(count(*)=41 and countif(recorded and operator_win and executed and y)=41
 and count(p)=40 and count(net)=40 and countif(net is null and cash_net is null)=1,
 'operator outcomes and prize coverage') from wins semi join documented using(bet_txid,bet_vout);
select checked(count(*)=14517 and countif(executed and y)=14517 and count(p)=14507 and count(b)=14507
 and countif(p<>submitted_win or b<>d or net<>p-b or cash_net<>net)=0,
 'new payment-derived wins') from wins anti join documented using(bet_txid,bet_vout);
create temp table firsts as select w.*,r.sats receipt,r.receiver,r.h receipt_h
 from wins w join '../cash/payments.parquet' r on w.payout_txid=r.tx and w.payment_vout=r.vout;
select checked(count(*)=14557 and count(distinct(payout_txid,payment_vout))=14557
 and countif(settlement_txid<>payout_txid or receipt_h<>settlement_height or sender<>receiver
 or receipt<=d or receipt-d<>cash_net or receipt<>p)=0,'first receipts') from firsts;
select checked(count(*)=10 and sum(d)=750000 and sum(receipt)=2809500
 and countif(p is not null or b is not null or net is not null or receipt=submitted_win)=0,
 'off-schedule receipts') from firsts where money_status='unsplit_chain_return';
select checked(count(*)=14547 and countif(e.physical<>w.receipt or e.addr<>w.sender or e.actor<>w.actor)=0,
 'ordinary payout trace') from firsts w join 'evidence.parquet' e on w.payout_txid=e.parent and w.payment_vout=e.vout
 where w.p>0;
select checked(count(*)=14544 and countif(w.p<>s.sats or s.h<w.receipt_h)=0,
 'confirmed first spends') from firsts w join 'spends.parquet' s on w.payout_txid=s.parent and w.payment_vout=s.vout
 where w.p>0;
create temp table extras as select w.bet_txid,w.bet_vout,r.tx,r.vout,r.sats,w.recorded
 from firsts w join prior x using(bet_txid,bet_vout)
 join '../cash/payments.parquet' r on x.payout_txid_claim=r.tx and r.receiver=w.sender
 and r.actor=w.actor and r.sats=w.receipt and r.h>w.receipt_h
 where r.payer in (from '../cash/payers.parquet') and r.multi_bet_txid is null;
select recorded,count(*),sum(sats) from extras group by recorded;
select checked(count(*)=26 and sum(sats)=138625000 and count(distinct(tx,vout))=26
 and count(distinct(bet_txid,bet_vout))=26,'additional receipt counts') from extras;
select checked(count(*)=0,'previously claimed additional output')
 from extras e semi join final f on e.tx=f.payout_txid and e.vout=f.payment_vout;
select checked(count(*)=14557 and countif(observed_net is distinct from cash_net+coalesce(e.sats,0))=0,
 'observed transfers') from firsts w left join extras e using(bet_txid,bet_vout);
select checked(count(*)=4 and countif(q.outputs[e.vout+1].value<>e.sats)=0,
 'four newly checked additional receipts') from extras e join 'nominated_bigquery.parquet' q on e.tx=q.hash;
select checked(count(*)=22 and countif(w.sats<>e.sats)=0,'22 prior separately named receipts')
 from extras e join '../cash/withheld41.parquet' w on e.tx=w.tx and e.vout=w.vout where w.exact;
select checked(count(*)=0,'additional payments counted twice') from extras e semi join firsts f on e.tx=f.payout_txid and e.vout=f.payment_vout;

create temp table bridge as
select case when x.status='recomputed_loss' then 'seed'
 when w.recorded then 'recorded' when w.p>0 then 'new'
 when w.bet_txid is not null then 'unsplit' else 'unchanged' end reason,
 count(*) as n,countif(x.bet_txid is null or f.bet_txid is null) missing_keys,
 countif(f.executed)-countif(x.executed) delta_bets,
 countif(f.executed and f.y)-countif(x.executed and x.y) delta_wins,
 countif(f.executed and not f.y)-countif(x.executed and not x.y) delta_losses,
 sum(coalesce(f.b,0)-coalesce(x.b,0)) delta_stake,
 sum(coalesce(f.p,0)-coalesce(x.p,0)) delta_prize,
 sum(coalesce(f.net,0)-coalesce(x.net,0)) delta_gain,
 sum(coalesce(f.cash_net,0)-coalesce(x.cash_net,0)) delta_settlement,
 sum(coalesce(f.observed_net,0)-coalesce(x.observed_net,0)) delta_observed,
 countif((x.executed,x.y,x.b,x.p,x.net,x.cash_net,x.observed_net) is distinct from
 (f.executed,f.y,f.b,f.p,f.net,f.cash_net,f.observed_net)) changed
 from prior x full join final f using(bet_txid,bet_vout) left join wins w using(bet_txid,bet_vout) group by all;
from bridge;
select checked(sum(n)=4504944 and sum(missing_keys)=0 and sum(delta_bets)=1373 and sum(delta_wins)=14517
 and sum(delta_losses)=-13144 and sum(changed) filter(reason='unchanged')=0
 and sum(delta_stake) filter(reason='seed')=-5207389662
 and sum(delta_stake)=17732365632 and sum(delta_prize)=47627622891,'ledger differences') from bridge;
copy (from bridge order by reason) to 'revised/BCH_ledger_bridge.csv' (header);
