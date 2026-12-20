-- Starters include unlinked bets. A bet continuing a previous Flat history
-- cannot start another Flat history, including when that history lacks a payment.
create temp table starters as
select b.actor,b.id,b.y,b.b,b.price,b.net,m.position=1 as linked,
 coalesce(m.position=1 and m.gaps=0,false) as retained
from bets b left join (from '../../bet-matching/reference/BCH-members.parquet' where rule=1) m using(id)
where m.position is null or m.position=1;
copy (select y,count(*) as starters,count(distinct actor) as players,countif(linked) as linked,
 countif(retained) as retained,count(net) as known_net,
 sum(b::hugeint*price)/1e20 as wagered_usd,sum(net::hugeint*price)/1e20 as known_net_usd,
 sum(b::hugeint*price) filter(retained)/1e20 as retained_wagered_usd,
 sum(net::hugeint*price) filter(retained)/1e20 as retained_net_usd
 from starters group by y order by y) to 'results/BCH-continuation.csv' (header);
select checked(countif(retained)=(select count(*) from kept where rule=1)
 and countif(linked and not retained)=(select missing_payments from published where rule=1)
 and sum(net::hugeint*price) filter(retained)=(select sum(first_net) from kept where rule=1),'Flat starters') from starters;
create temp table opening as
select e.id,e.actor,l.multi,l.recorded,l.money_status,l.y,l.b,l.d,l.p,l.f,l.net,l.m_num,l.m_den,
 l.payout_txid,l.payment_vout,l.combined_sats,e.price,
 l.b::hugeint*l.m_num//l.m_den as scheduled,
 l.b::hugeint*e.price as usd_volume,l.net::hugeint*e.price as usd_net
from events e join ledger l using(bet_txid,bet_vout)
semi join (from starters where retained) a using(id);
select checked(count(*)=(select count(*) from kept where rule=1) and count(distinct id)=count(*)
 and countif(net is distinct from p-b or p<0 or b<=0)=0
 and sum(usd_net)=(select sum(first_net) from kept where rule=1),'Flat opening ledger join') from opening;
-- The additional payment file contains physical outpoints recovered after the original flow census.
create temp view ordinary as
select parent,vout,payout,physical,proof_vout from paid union all
select s.tx as parent,s.vout,s.sats,e.physical,e.vout
from '../../sd-history-rebuild-980113-game-records/payments/selected.parquet' s
join '../../sd-history-rebuild-980113-game-records/flows/evidence.parquet' e on s.tx=e.parent and s.vout=e.vout
where not s.off_schedule;
create temp table proof as
with all_claims as (
 select payout_txid,payment_vout,count(*) as claims,sum(p) as total
 from ledger where executed and p>0 group by all)
select o.*,c.claims,c.total,t.payout,t.physical,t.proof_vout,
 case when o.p=0 then 'zero_prize'
 when t.physical is null then 'no_outpoint'
 when c.total<>t.payout or c.total>t.physical or t.proof_vout<>o.payment_vout then 'check_amount'
 when c.claims>1 then 'shared_output'
 when o.p=t.physical then 'exact_output'
 when o.p+o.f=t.physical then 'with_refund' else 'additional_transfer' end as evidence
from opening o left join all_claims c using(payout_txid,payment_vout)
left join ordinary t on o.payout_txid=t.parent and o.payment_vout=t.vout;
select checked(count(*)=(select count(*) from opening) and count(distinct id)=count(*),'Flat payment key') from proof;
select checked(countif(evidence in ('no_outpoint','check_amount'))=0,'uncovered opening prizes') from proof;
copy (select y,recorded,multi,money_status,evidence,count(*) as bets,
 countif(y and p<>scheduled) as differs_from_schedule,
 countif(y and p=0) as unpaid_wins,countif(not y and p>0) as paid_losses,
 sum(usd_volume)/1e20 as wagered_usd,sum(usd_net)/1e20 as net_usd
from proof group by all order by all) to 'results/BCH-flat-audit.csv' (header);
copy (with ordered as (
 select *,row_number() over(order by usd_net desc,id) as pos,count(*) over() as n from proof)
select count(*) bets,count(distinct actor) players,
 max(usd_net)/1e20 largest_opening_gain_usd,sum(usd_net) filter(pos<=(n+99)//100)/1e20 top1pct_opening_gain_usd,
 sum(usd_net) filter(pos>(n+99)//100)/1e20 other_opening_net_usd
from ordered) to 'results/BCH-flat-concentration.csv' (header);
