create temp table evidence as
select tx parent,vout,sats physical,sender addr,paid_h,actor from '../payments/review.parquet' group by all;
select checked(count(*)=count(distinct(parent,vout)) and count(addr)=count(*)
 and count(physical)=count(*) and min(physical)>0,'inconsistent candidate evidence'),count(*) from evidence;
select checked(count(*)=0,'previously claimed outpoints') from evidence semi join '../previous/figure4/BCH_paid.parquet' using(parent,vout);
select checked(count(*)=0,'unmatched on-chain receipts') from evidence e
 anti join '../cash/payments.parquet' p on e.parent=p.tx and e.vout=p.vout and e.addr=p.receiver
 and e.physical=p.sats and e.actor=p.actor and e.paid_h=p.h;
copy evidence to 'evidence.parquet' (compression zstd);

create temp table traces as
select hash tx,block_number::int h,input_count::int nin,
 list_transform(inputs,x->struct_pack(vin:=x.index::int,parent:=x.spent_transaction_hash,vout:=x.spent_output_index::int,
 sats:=x.value::bigint)) ins,
 list_transform(outputs,x->struct_pack(vout:=x.index::int,sats:=x.value::bigint,
 addr:=coalesce(x.addresses[1],'script:'||lower(x.script_hex)))) outs
 from read_parquet('matches_*.parquet',union_by_name=true);
select checked(count(*)=count(distinct tx) and countif(nin<>len(ins))=0 and max(h)<=980113,
 'source coverage'),min(h),max(h),count(*) from traces;
create temp table trace_inputs as select tx,h,i.* from (select tx,h,unnest(ins) i from traces);
create temp table new_inputs as select a.* from trace_inputs a
 anti join '../previous/figure4/alternatives/BCH_in.parquet' b using(tx);
create temp table spends as
select i.parent,i.vout,i.tx,i.sats,i.h from new_inputs i semi join evidence using(parent,vout)
union all
select i.parent,i.vout,i.tx,i.sats,s.h from '../previous/figure4/alternatives/BCH_in.parquet' i
 semi join evidence using(parent,vout) join (select tx,min(h) h from '../previous/figure4/BCH_spend.parquet' group by tx) s using(tx);
select checked(count(*)=count(distinct(parent,vout)) and countif(sats<>physical or h<paid_h)=0,
 'mismatched spend'),count(*),count(distinct tx),sum(sats) from spends join evidence using(parent,vout);
select count(*),count(distinct tx),sum(sats) from trace_inputs
 semi join (select parent from 'candidates.parquet' where vout is null) using(parent);
select kind,count(*),count(s.tx),count(distinct s.tx),sum(s.sats) from
 (select distinct kind,tx as parent,vout from '../payments/review.parquet') e left join spends s using(parent,vout) group by all;
select checked(count(*)=0,'untraced accepted wager input') from '../previous/figure4/BCH_inputs.parquet'
 semi join evidence using(parent,vout) anti join spends using(parent,vout,tx,sats);
select checked(count(*)=0,'untraced candidate wager input') from '../previous/order/BCH-funds.parquet'
 semi join evidence using(parent,vout) anti join spends using(parent,vout);
copy spends to 'spends.parquet' (compression zstd);
copy (select tx,vin,parent,vout,sats from new_inputs semi join spends using(tx)) to 'new_in.parquet' (compression zstd);
copy (select tx,o.* from (select tx,unnest(outs) o from traces semi join new_inputs using(tx) semi join spends using(tx)))
 to 'new_out.parquet' (compression zstd);
copy (select tx,vin,parent,vout,sats from trace_inputs t
 semi join '../payments/candidates.parquet' c on t.tx=c.bet_txid
 anti join '../previous/figure4/BCH_users.parquet' using(tx)) to 'new_funding.parquet' (compression zstd);
select count(*),count(distinct tx) from 'new_funding.parquet';
select count(*),count(distinct parent) from 'new_funding.parquet' anti join '../previous/figure4/BCH_sources.parquet' using(parent);
select count(*),count(distinct addr) from 'new_out.parquet' anti join '../previous/figure4/alternatives/BCH_nodes.parquet' using(addr);
select count(*),count(distinct addr) from evidence anti join '../previous/figure4/alternatives/BCH_nodes.parquet' using(addr);
select count(*),count(distinct tx) from 'new_in.parquet';
