-- Run in a fresh DuckDB session with the prepared private inputs.
CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END;

create view us as from 'BCH_users.parquet';
create view ins as from 'BCH_inputs.parquet';
create view src as from 'BCH_sources.parquet';
create view nodes as from 'BCH_nodes.parquet';
create view meta as from 'meta.parquet';
create view paid as from 'BCH_paid.parquet';
create view spent as from 'BCH_spend.parquet';
create view dest as from 'BCH_dest.parquet';
create view recycled as select parent,vout,payout,physical from paid union all select f.parent,p.vout,p.payout,p.physical from read_csv('pref.csv',header=false,columns={'parent':'VARCHAR','tx':'BIGINT'}) f join 'BTC_paid.parquet' p on p.parent=f.tx;

-- Count each wager, input and payment output once before joining.

select checked(count(*)=count(distinct tx) and sum(bets)=4371467 and sum(stake)=25764144254994,'wager population') from us;

select checked(count(*)=count(distinct(parent,vout)) and count(*)=count(distinct(tx,vin)) and min(sats)>=0 and count(sats)=count(*),'funding outpoints') from ins;

select checked(count(*)=count(distinct(parent,vout)) and sum(payout)=25281832482209 and count(*)=1061801,'payment outpoints') from paid;

select checked(count(*)=count(distinct(parent,vout)) and countif(solo=1)=count(distinct tx) filter(solo=1),'repeated first spend') from spent;

select checked(count(*)=count(distinct(tx,vout)) and count(sats)=count(*) and min(sats)>=0,'repeated output') from dest;

-- Allocate the accepted stakes of one transaction across its inputs.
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

-- Keep the remainder of a mixed output in the unresolved category.
create temp table parts as
select tx,vin,kind,tags,coalesce(payout,sats) component from funding
union all select tx,vin,'funding_transaction_missing','',physical-payout from funding where physical>payout;

select checked(count(*)=(select count(*) from ins) and countif(used<>sats)=0,'split not conserved') from (select tx,vin,sum(component) used from parts group by all) join ins using(tx,vin);
copy (select 'BCH' chain_id,kind funding_classification,tags funding_source_categories,count(*) component_count,fsum(wagered::hugeint*component/total) proportional_stake_sats_heuristic
from parts join totals using(tx) group by all order by 2,3) to 'BCH_funding.csv' (header);

select checked(abs(sum(proportional_stake_sats_heuristic)-25764144254994)<1,'stake not conserved') from 'BCH_funding.csv';

-- Follow the first spend. The payment recipient defines the original cluster.
create temp table pay as select p.*,n.actor owner_id,s.tx spend,s.solo,s.sats from paid p left join nodes n using(addr) left join spent s using(parent,vout);

select checked(count(*)=1061801 and countif(sats<>physical)=0 and count(sats)=(select count(*) from spent),'spends not bijective'),count(owner_id),countif(actor<>owner_id) from pay;
create temp table outs as select pay.parent,pay.vout origin,spend,d.vout,d.sats,pay.physical,pay.payout,pay.owner_id,n.actor destination,m.service_name,m.tags,m.banned,m.conflicted
from pay join dest d on pay.spend=d.tx left join nodes n on n.addr=d.addr left join meta m on m.actor=n.actor where pay.solo=1;

select checked(count(*)=(select count(*) from dest) and count(*)=count(distinct(spend,vout)),'duplicated destination') from outs;
create temp table fees as select spend,min(physical) total,sum(sats) allocated,count(*) outputs from outs group by spend;

select checked(count(*)=(select countif(solo=1) from pay) and countif(allocated>total)=0,'unbalanced spend') from fees;

-- Partition all physical payments before selecting the destination panel.
copy (select 'BCH' chain_id,case
 when physical<>payout then 'combined_'||case when spend is null then 'unspent' when solo=0 then 'multiple_inputs' else 'single_input' end when spend is null then 'unspent' when solo=0 then 'multiple_inputs' else 'single_input' end as status,
 count(*) payment_outputs,sum(physical) physical_sats,sum(payout) payment_sats,sum(allocated) destination_sats,sum(total-allocated) fee_sats
from pay left join fees using(spend) group by all order by 2) to 'BCH_coverage.csv' (header);
copy (select 'BCH' chain_id,if(owner_id=destination,'bettor_cluster','external_cluster') destination_scope,
 coalesce(service_name,'[unattributed]') destination_actor,coalesce(array_to_string(tags,','),'') destination_categories,
 coalesce(banned,false) destination_cluster_quarantined,coalesce(conflicted,false) destination_attribution_conflict,
 'exact_single_input_output_value' value_allocation_confidence,count(*) output_count,sum(sats) exact_allocable_destination_output_sats
from outs where physical=payout and sats>0 group by all order by 2,3,4) to 'BCH_destinations.csv' (header);
from 'BCH_coverage.csv';
select funding_classification,sum(proportional_stake_sats_heuristic)/1e8 from 'BCH_funding.csv' group by all;
