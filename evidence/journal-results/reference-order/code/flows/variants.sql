-- An unresolved return changes the population only if the underlying wager is retained.
create view a as from '../ledger/BCH.parquet' where executed;
create view b as from '../ledger/BCH-unresolved.parquet' where executed;
create temp table keyed as select x.bet_txid,x.bet_vout,x.b,x.p,x.payout_txid,x.payment_vout from a x
 where x.b is not null or x.p>0;
select checked(count(*)=0,'changed observations in flow numerator or denominator')
 from keyed k full join (select * from b where b.b is not null or b.p>0) z using(bet_txid,bet_vout)
 where k.bet_txid is null or z.bet_txid is null or k.b is distinct from z.b or k.p is distinct from z.p
 or (k.p>0 and (k.payout_txid is distinct from z.payout_txid or k.payment_vout is distinct from z.payment_vout));
copy (
select 'as_wins' variant,count(*) as bets,count(distinct bet_txid) as transactions,count(b) as known_stakes,
 sum(b) as stake_sats,countif(p>0) payments,sum(p) payment_sats,count(net) results,sum(b) filter (net is not null) turnover_sats
 from a union all
select 'unresolved',count(*),count(distinct bet_txid),count(b),sum(b),countif(p>0),sum(p),count(net),sum(b) filter (net is not null)
 from b) to 'revised/BCH_variants.csv' (header);
from 'revised/BCH_variants.csv';
select checked(max(bets)-min(bets)=10 and min(known_stakes)=max(known_stakes) and min(payments)=max(payments)
 and min(stake_sats)=max(stake_sats) and min(payment_sats)=max(payment_sats),'variant bridge') from 'revised/BCH_variants.csv';
select checked(count(*)=14557 and countif(s.tx is distinct from b.payout_txid or s.vout is distinct from b.payment_vout
 or s.h is distinct from b.payout_height or s.tx is distinct from b.settlement_txid)=0,'selected payments')
 from '../payments/selected.parquet' s join a b using(bet_txid,bet_vout);
