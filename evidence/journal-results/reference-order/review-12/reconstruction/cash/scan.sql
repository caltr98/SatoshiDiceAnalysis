create temp table requested as from 'cash/requested.parquet';
create temp table payers as from 'cash/payers.parquet';
create temp view scan_data as
select hash tx,block_number::integer h,block_timestamp::timestamp ts,
       inputs[1].addresses[1] payer,input_count::integer nin,
       inputs[1].spent_transaction_hash parent,inputs[1].spent_output_index::integer parent_vout,
       list_transform(outputs, x -> struct_pack(vout:=x.index::integer,receiver:=if(len(x.addresses)=1,x.addresses[1],null),sats:=x.value::bigint)) paid
from read_parquet(getvariable('paths'))
where hash in (from requested) or inputs[1].addresses[1] in (from payers);
copy (from scan_data) to (getvariable('target')) (format parquet,compression zstd);
select count(*) payments, sum(len(paid)) outputs, min(h),max(h) from read_parquet(getvariable('target'));
