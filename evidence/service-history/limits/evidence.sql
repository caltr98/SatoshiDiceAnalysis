create temp table games as select distinct g,game as address from 'ledger/BCH-unresolved-events.parquet';
create temp table caps as select g,address,max(maximum_stake_sats) earlier,min(maximum_stake_sats) later
 from 'history/bch/bch-menu.csv' join games using(address) group by all;
create temp table evidence as
select l.bet_txid,l.bet_vout,block_height h,block_time,game_id,g,regime,
 sent_sats,played_sats,recorded,coalesce(overmax,false) and recorded capped,
 coalesce(operator_error='Bet under allowed minimum bet',false) rejected,
 (disposition='accepted' and coalesce(ledger_win,false) and direct_sats>sent_sats) is_paid,
 (disposition='accepted' and coalesce(ledger_win,false) and
 direct_sats = floor(sent_sats*multiplier)::bigint) exact_paid,
 direct_sats,multiplier,earlier,later from 'history/bch/linked-outpoints.parquet' l join caps using(address);
select if(count(*)=4504944 and count(distinct(bet_txid,bet_vout))=count(*) and countif(recorded)=2638840
 and countif(recorded and (played_sats is null or played_sats<=0))=0,true,error('BCH keys or recorded stakes')) from evidence;
copy evidence to 'limits/evidence.parquet' (compression zstd);
copy (select g,regime,count(*) outputs,countif(recorded) records_n,countif(capped) capped_n,
 countif(is_paid) paid_n,countif(exact_paid) exact_n,min(h) filter(capped) first_cap,
 min(played_sats) filter(capped) cap_lo,max(played_sats) filter(capped) cap_hi,
 min(h) filter(rejected) first_rejection,max(h) filter(rejected) last_rejection,
 max(h) filter(is_paid and sent_sats<1000000 and h<600580) last_small_early,
 min(h) filter(is_paid and sent_sats<1000000 and h>627750) first_small_late
 from evidence group by all order by 1,2) to 'limits/periods.csv' (header);
copy (select h,game_id,g,block_time,bet_txid,bet_vout,sent_sats from evidence where rejected order by 1,2) to 'limits/rejections.csv' (header);
select g,earlier,later,max(sent_sats) filter(h<635034 and exact_paid),max(sent_sats) filter(h>=635034 and exact_paid),
 max(h) filter(h<640933 and sent_sats>later and exact_paid),countif(h>=635034 and is_paid and sent_sats>later),
 countif(capped and played_sats<>later),max(h) filter(is_paid and sent_sats<1000000 and h<600580),
 min(h) filter(is_paid and sent_sats<1000000 and h>627750) from evidence group by all order by 1;
