-- Ordinary prizes only. All newly matched physical spends are uniquely keyed.
create temp table extra_paid as
 select s.tx parent,s.vout,s.sats payout,e.physical,e.addr
 from '../payments/selected.parquet' s join 'evidence.parquet' e on s.tx=e.parent and s.vout=e.vout
 where not off_schedule;
select checked(count(*)=14547 and countif(payout<>physical)=0,'additional ordinary prizes') from extra_paid;
select checked(count(*)=0,'extra transfer double counted')
 from extra_paid p join '../payments/additional.parquet' a on p.parent=a.tx and p.vout=a.vout;
create or replace view original as select parent,vout,payout,physical,addr
 from '../previous/figure4/BCH_paid.parquet' union all from extra_paid;
create or replace view allnodes as from '../previous/figure4/alternatives/BCH_nodes.parquet'
 union all from 'new_nodes.parquet';
select checked(count(*)=count(distinct addr) and count(actor)=count(*),'ambiguous recipient mapping') from allnodes;
create temp table extra_sources as select parent,bool_or(coin) coin,count(distinct actor) nw,
 if(count(distinct actor)=1,min(actor),null) source_actor,countif(actor is null) unmapped
 from 'new_parent.parquet' left join allnodes using(addr) group by parent;
create or replace view src as from '../previous/figure4/BCH_sources.parquet' union all from extra_sources;
create or replace view ins as
 select tx,vin,parent,vout,sats from '../previous/figure4/BCH_inputs.parquet' semi join us using(tx)
 union all from 'new_funding.parquet' semi join us using(tx);
select checked(count(*)=0,'funding source not traced') from ins anti join src using(parent);
create temp table extra_spent as from 'spends.parquet' semi join extra_paid using(parent,vout);
select checked(count(*)=14544,'additional ordinary spends') from extra_spent;
create or replace view spent as select parent,vout,tx,sats,h from '../previous/figure4/BCH_spend.parquet'
 union all from extra_spent;
create or replace view vin as from '../previous/figure4/alternatives/BCH_in.parquet'
 union all from 'new_in.parquet' semi join extra_spent using(tx);
create or replace view vout as from '../previous/figure4/alternatives/BCH_out.parquet'
 union all from 'new_out.parquet' semi join extra_spent using(tx);
select checked(count(*)=0,'missing or additional first spend') from vin semi join original using(parent,vout)
 anti join spent using(parent,vout,tx,sats);
select checked(count(*)=0,'additional funding outpoint discrepancy')
 from 'new_funding.parquet' f semi join us using(tx) anti join
 (select t.txkey tx,vin,parent,vout from '../previous/order/BCH-funds.parquet'
 join '../previous/order/BCH-transactions.parquet' t using(h,pos)) r using(tx,vin,parent,vout);
