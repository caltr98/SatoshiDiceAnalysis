-- Use only the earlier unresolved rows for the unsupported draw classifications.
create view former as from 'previous/ledger/BCH.parquet';
create view historic as from '../sd-history-rebuild-980113/ledger/BCH.parquet';
create temp table restore as select h.* from historic h semi join
 (select bet_txid, bet_vout from former where status='recomputed_loss' and multi) s using(bet_txid,bet_vout);
select checked(count(*)=13144 and countif(executed or not barrier or recorded or y is not null or b is not null)=0
 and sum(d)=5207389662,'incorrect draw reversal') from restore;
create temp table selected as from 'payments/selected.parquet';
create temp table patch as
select l.* replace (
 true as executed,true as y,if(c.off_schedule,null,l.d) as b,
 if(c.off_schedule,null,c.sats) as p,if(c.off_schedule,null,0)::bigint as f,
 0::bigint as r,0::bigint as a,if(c.off_schedule,null,c.sats-l.d) as net,
 c.sats-l.d as cash_net,if(c.off_schedule,null,c.sats-l.d) as alt_net,
 if(c.off_schedule,null,c.sats) as sched_win, if(c.off_schedule,null,0)::bigint as sched_loss,
 if(l.recorded,l.status,'blockchain_win') as status,
 if(c.off_schedule,'unsplit_chain_return','verified_chain_return') as money_status,
 c.vout as payment_vout,c.sats as combined_sats,0::bigint as unexplained_sats,
 c.sats-l.d+coalesce(e.sats,0) as observed_net,
 if(c.off_schedule,null,0)::bigint as excess_sats,if(c.off_schedule,null,0)::bigint as remaining_sats)
from former l join selected c using(bet_txid,bet_vout)
left join 'payments/additional.parquet' e using(bet_txid,bet_vout);
select checked(count(*)=14557 and countif(p<>d::hugeint*m_num//m_den or y=false or payout_txid is null)=0
 and countif(b is null)=10 and sum(observed_net-cash_net)=138625000,'payment component check') from patch;
copy (
select l.* from former l anti join selected using(bet_txid,bet_vout) where status is distinct from 'recomputed_loss'
union all by name from restore union all by name from patch
) to 'ledger/BCH.parquet' (compression zstd);
copy (
select * from 'ledger/BCH.parquet' where money_status is distinct from 'unsplit_chain_return'
union all by name select l.* from former l semi join (from selected where off_schedule) s using(bet_txid,bet_vout)
) to 'ledger/BCH-unresolved.parquet' (compression zstd);
create view stats as select filename, multi, count(*) candidates, countif(executed) bets,countif(y) wins,
 countif(not y) losses,countif(executed and y is null) uncertain,countif(not executed) unverified,
 count(b) stakes,count(net) results,count(cash_net) settlements,sum(b) staked, sum(p) paid,sum(net) as gain, sum(cash_net) as transfers,
 sum(observed_net) observed,countif(evidence_status='recomputed_roll') as seed_only
 from read_parquet(['ledger/BCH.parquet','ledger/BCH-unresolved.parquet'],filename=true) group by all;
copy (from stats order by filename,multi) to 'qa/ledger.csv' (header);
select checked(count(*)=4 and sum(seed_only)=0 and bool_and(bets=case when not multi then 1743934
 when filename='ledger/BCH.parquet' then 2628906 else 2628896 end),'population bridge') from stats;
select checked(count(*)=4504944 and count(distinct(bet_txid,bet_vout))=4504944
 and countif(multi and y and net is null)=11 and countif(barrier=false and executed)=0,'bet keys and outcomes') from 'ledger/BCH.parquet';
select checked(countif(money_status='below_posted_multiplier')=291 and countif(money_status='capped_stake_refund')=74,
 'earlier corrections preserved') from 'ledger/BCH.parquet';
