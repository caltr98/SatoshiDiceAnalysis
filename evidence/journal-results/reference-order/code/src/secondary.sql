-- Ten added wins have no identifiable split. Restore just these rows for the alternative.
create temp table ten as select id,bet_txid,bet_vout from 'ledger/BCH-events.parquet' where money_status='unsplit_chain_return';
create temp table before as select f.* from 'previous/ledger/BCH-events.parquet' f semi join ten using(id,bet_txid,bet_vout);
select checked(count(*)=10 and bool_and(barrier and not executed and y is null and net is null and b is null),'secondary keys') from before;
copy (select a.* from 'ledger/BCH-events.parquet' a anti join ten using(id) union all by name from before)
 to 'ledger/BCH-unresolved-events.parquet' (compression zstd);
select checked(count(*)=4504944 and count(distinct id)=4504944 and countif(executed)=4372830 and countif(y=1)=1076359,
 'secondary population') from 'ledger/BCH-unresolved-events.parquet';
