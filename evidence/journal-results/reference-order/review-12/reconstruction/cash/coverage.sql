-- File inventory compares height intervals, transaction counts and complete output parts.
create temp table bq as
select file_name,num_rows,row_number() over(order by file_name)-1 as idx
from parquet_file_metadata('../../../../incoming/bigquery/bch_transactions_478559_845676-*.parquet');
create temp table bq_parts as
select regexp_extract(file_name,'early([0-9]+)',1)::integer as first_idx,num_rows as transactions_kept
from parquet_file_metadata('cash/archive/early*.parquet');
create temp table part_counts as
select idx//100*100 first_idx, count(*) parts, sum(num_rows) raw_transactions from bq group by all;
copy (
select * from part_counts full join bq_parts using(first_idx) order by first_idx
) to 'qa/BCH-early-inputs.csv' (header);
select checked(count(*)=(select count(*) from part_counts) and countif(transactions_kept is null or raw_transactions is null)=0
 and sum(raw_transactions)=147697344,'all BigQuery transactions and corresponding chunks') from 'qa/BCH-early-inputs.csv';
create temp table late_parts as
select regexp_extract(file_name,'late([0-9]+)',1)::integer as lo,num_rows as transactions_kept
from parquet_file_metadata('cash/archive/late*.parquet');
copy (
select m.lo,m.hi,m.bytes,a.transactions,a.blocks,p.transactions_kept
from 'qa/order-shard-metadata.csv' m left join 'audit/history/qa/bch-late-files.csv' a on a.first_height=m.lo and a.last_height=m.hi
left join late_parts p using(lo) order by lo
) to 'qa/BCH-late-inputs.csv' (header);
select checked(count(*)=135 and min(lo)=845677 and max(hi)=980113 and sum(blocks)=980113-845676 and countif(transactions is null)=0,
 'known complete local shard manifest') from 'qa/BCH-late-inputs.csv';
select count(*) expected,count(transactions_kept) archives_scanned, sum(transactions) transactions, sum(transactions) filter(transactions_kept is not null) transactions_scanned
from 'qa/BCH-late-inputs.csv';
