select checked(count(*)=count(distinct(parent,vout)) and count(*)=count(distinct(tx,vin))
 and min(sats)>=0 and count(sats)=count(*),'funding outpoints'),count(*) from ins;
select checked(count(*)=count(distinct(parent,vout)) and sum(payout)=(select sum(p) from bets)
 and count(addr)=count(*) and min(physical-payout)>=0,'payment outpoints'), count(*), sum(payout) from paid;
select checked(count(*)=count(distinct(parent,vout)) and count(*)=count(distinct(tx,vin))
 and min(sats)>=0 and count(sats)=count(*),'first spend inputs') from vin;
select checked(count(*)=count(distinct(tx,vout)) and count(sats)=count(*) and min(sats)>=0,'first spend outputs') from vout;
select checked(count(*)=0,'spent key mismatch') from spent anti join vin using(parent,vout,tx,sats);
select checked(count(*)=0,'missing output mapping') from vout anti join allnodes using(addr);
create temp table matched as select i.tx,i.sats,p.payout,p.physical,n.actor owner_id
 from vin i left join paid p using(parent,vout) left join allnodes n on p.addr=n.addr;
select checked(count(*)=(select count(*) from vin) and countif(physical<>sats)=0
 and countif(payout>0 and owner_id is null)=0 and count(payout)=(select count(*) from spent),
 'owner, spent key or value mismatch') from matched;
create temp table sp as select tx,count(*) nin,count(payout) np,sum(sats)::bigint total,
 sum(payout)::bigint pv,min(owner_id) owner_id,count(distinct owner_id) owners,
 countif(physical<>payout) extras from matched group by tx;
drop table matched;
select checked(count(*)=(select count(distinct tx) from spent) and countif(pv<=0 or total<pv or pv is null or owners<>1)=0,
 'first spend coverage or owners'),count(*),sum(np),sum(pv) from sp;
