create temp table funding as
select i.tx,i.vin,i.parent,i.vout,i.sats,u.nin,u.bets,u.stake,
case when p.parent is not null then 'direct_satoshidice_payout_recycling'
 when s.coin then 'coinbase_origin'
 when m.service_name is not null and not (m.banned or m.conflicted) then 'attributed_single_source_cluster'
 when s.source_actor is not null then 'unattributed_single_source_cluster'
 else 'funding_transaction_missing' end as kind,
if(kind='attributed_single_source_cluster',array_to_string(m.tags,','),'') as tags,
p.physical,p.payout
from ins i join us u using(tx) left join src s using(parent) left join meta m on m.actor=s.source_actor
left join recycled p on i.parent=p.parent and i.vout=p.vout;
create temp table totals as select tx,sum(sats)::bigint total,count(*) inputs,min(stake) wagered,min(nin) expected from funding group by tx;
select checked(count(*)=(select count(*) from us) and sum(inputs)=(select count(*) from ins) and countif(total<wagered or total<=0 or inputs<>expected)=0,'input coverage and stake limits') from totals;
select checked(countif(physical<>sats)=0,'reused prevout value mismatch'),countif(physical<>payout),sum(physical-payout) from funding;
create temp table parts as
select tx,vin,kind,tags,coalesce(payout,sats) component from funding
union all select tx,vin,'funding_transaction_missing','',physical-payout from funding where physical>payout;
select checked(count(*)=(select count(*) from ins) and countif(used<>sats)=0,'split not conserved') from (select tx,vin,sum(component) used from parts group by all) join ins using(tx,vin);
create macro service(taglist) as coalesce(nullif(array_to_string(list_sort(list_filter(list_transform(string_split(coalesce(taglist,''),','),tag -> case tag
when 'exchange' then 'Exchange' when 'miner' then 'Miner / mining pool' when 'service' then 'Service' when 'wallet_service' then 'Wallet service' when 'market' then 'Market' when 'gambling' then 'Gambling' when 'organization' then 'Organization' when 'software_project' then 'Software project' when 'mixing_service' then 'Mixing service' end),x -> x is not null)), ' + '),''),'Other labelled category');
create temp table leftcat as select tx,case kind
 when 'direct_satoshidice_payout_recycling' then 'Earlier SatoshiDice payouts'
 when 'coinbase_origin' then 'Coinbase reward'
 when 'attributed_single_source_cluster' then service(tags)
 else 'Unidentified or unresolved' end label_name,sum(component)::bigint value_cat
from parts where component>0 group by all;
select checked(countif(owners<>1)=0,'different payout owners') from sp;
create temp table rightcat as select o.tx,
case when sp.owner_id=n.actor then 'Same cluster'
 when m.banned or m.conflicted or m.service_name is null then 'Unidentified payout recipient'
 when m.service_name='satoshidicecom' then 'SatoshiDice'
 when len(m.tags)>0 then service(array_to_string(m.tags,','))
 else 'Named service, no type' end label_name,sum(o.sats)::bigint value_cat
from vout o join sp using(tx) left join allnodes n on o.addr=n.addr left join meta m on m.actor=n.actor group by all;
create temp table fees as select tx,total-sum(value_cat) fee from rightcat join sp using(tx) group by tx,total;
select checked(count(*)=(select count(*) from sp) and min(fee)>=0,'spend balance or missing tx'),sum(fee) from fees;
delete from rightcat where value_cat=0;
insert into rightcat select tx,'Transaction fees',fee from fees where fee>0;
create temp table flows as
select 'funding' side_id,tx,label_name,value_cat,total,wagered focus,(inputs=1 and value_cat=total) baseline,inputs::bigint ninputs,1::bigint nout,0::bigint extras from leftcat join totals using(tx) where wagered is not null
union all
select 'destinations',tx,label_name,value_cat,total,pv,nin=1 and pv=total,nin,np,extras from rightcat join sp using(tx);
create temp table breakdown as select *,sum(value_cat) over(partition by side_id,tx) balance,
case when baseline then 'sole' when total=focus or (side_id='funding' and total=value_cat) then 'pure' else 'mixed' end stratum,
greatest(0::bigint,focus-(total-value_cat)) lo,least(focus,value_cat) hi,focus::hugeint*value_cat/total pr from flows;
select checked(countif(total<>balance or focus<=0 or focus>total or lo>hi or pr<lo-1 or pr>hi+1 or (stratum<>'mixed' and lo<>hi))=0,'balance and bounds'),min(focus),max(total) from breakdown;
