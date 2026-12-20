create temp view members as
select false as side,* from '@C@-members.parquet' union all
select true as side,* from '@C@-parallel-members.parquet';
-- Explicit DECIMAL avoids Parquet converting HUGEINT products to doubles.
-- Price the full step at its transaction day. Check against every outpoint
-- independently in payments.sql.
create temp view priced as
select m.* exclude(usd_stake,usd_net), (m.cash::hugeint*e.price)::decimal(38,0) usd_stake,
 (m.gain::hugeint*e.price)::decimal(38,0) usd_net
from members m join '../ledger/@C@-events.parquet' e on m.token=e.id
where m.gaps=0;
create temp table steps as
with gains as (
 select *,sum(gain) over w as balance,
 lag(y) over w as prev_y,lag(b) over w as prev_b,
 first_value(cash) over w as opening
 from priced window w as (partition by side,rule,whole_key order by position))
select *,max(cash+gain-balance) over w as required,
 greatest(0,max(balance) over (partition by side,rule,whole_key order by position
 rows between unbounded preceding and 1 preceding)) as prior_peak
 from gains window w as (partition by side,rule,whole_key order by position);
create temp table kept as
select side,rule,actor,whole_key,game,count(*) n,max(h)-min(h) span,
 min(arank) first_rank,max(arank) last_rank,min(seq) lo,max(seq) hi,
 sum(outputs)::bigint wagers,sum(cash)::bigint stake,sum(gain)::bigint net,max(required)::bigint capital,
 min(opening) opening,max(balance)::bigint peak,min(position) filter(balance>0) first_hit,
 bool_or(coalesce(prev_y=0 and b>prev_b,false)) raised,
 sum(usd_stake) as priced_stake,sum(usd_net) as priced_net,
 sum(usd_net) filter(position=1) as first_net,sum(usd_net) filter(position>1) as later_net,
 sum(usd_stake)/1e20 as stake_usd,sum(usd_net)/1e20 as net_usd,
 sum(usd_net) filter(position=1)/1e20 as first_usd,sum(usd_net) filter(position>1)/1e20 as later_usd
from steps group by all;
select checked(countif(capital<opening or n<2 or first_net+later_net<>priced_net
 or (first_hit is null and net>0) or (first_hit=n and net<=0))=0,'gain and first passage') from kept;
copy (select * exclude(side) from kept where not side) to '@C@-kept.parquet' (compression zstd);
copy (select * exclude(side) from kept where side) to '@C@-parallel-kept.parquet' (compression zstd);
create temp view summary as
with exclusions as (select side,rule,count(distinct whole_key) filter(gaps>0) unknown_n
 from members group by all)
select side,rule,count(*) as streaks,max(unknown_n) as missing_payments,sum(n) as steps,sum(wagers) as bets,
 count(distinct actor) as players,countif(net>0) as ahead,countif(net=0) as even_n,countif(net<0) as behind,
 sum(priced_stake)/1e20 as wagered,sum(priced_net)/1e20 as result,median(capital) as median_sats,
 countif(first_hit is null) as no_gain,countif(first_hit=n) as stops,
 countif(first_hit<n and net>0) as positive,countif(first_hit<n and net=0) as ties,
 countif(first_hit<n and net<0) as negative,
 sum(first_net)/1e20 as first_usd,sum(later_net)/1e20 as later_usd
from kept join exclusions using(side,rule) group by side,rule;
select checked(countif(streaks<>no_gain+stops+positive+ties+negative)=0,'endings') from summary;
copy (select * exclude(side) from summary where not side order by rule) to '@C@-streaks.csv' (header);
copy (select * exclude(side) from summary where side order by rule) to '@C@-parallel-streaks.csv' (header);

-- Use the baseline decimal grid, preserving integer comparisons at boundaries.
create temp table grid as
select row_number() over(order by scaled)-1 as k,scaled,target
from '../baseline/trajectory-bounds-20261216/@C@/grid.csv';
select checked(count(*)=34 and min(scaled)=0 and max(scaled)=100000000000000,'target grid') from grid;
copy (select k,target from grid order by k) to '@C@-grid.csv' (header);
create temp table peaks as
select side,rule,whole_key,position,opening,required,balance,prior_peak
from steps where balance>prior_peak;
drop table steps;
create temp table hits as
select side,rule,whole_key,position,k,required,opening
from peaks cross join grid
where (k=0 and prior_peak=0) or (k>0 and
 prior_peak*1000000000000<scaled::hugeint*opening and balance*1000000000000>=scaled::hugeint*opening);
select checked(count(*)=(select count(first_hit) from kept) and countif(first_hit<>position)=0,'zero target') from hits join kept using(side,rule,whole_key) where k=0;
select checked(countif(required<opening or required>capital)=0,'first-hit capital') from hits join kept using(side,rule,whole_key,opening);
copy (select * replace(required::bigint as required) from hits) to '@C@-hits.parquet' (compression zstd);
copy (select side,rule,k,count(*) hits from hits group by all order by all) to '@C@-targets.csv' (header);
copy (with deltas as (select rule,k,(required//gcd(required,opening))::bigint num,
 (opening//gcd(required,opening))::bigint den,count(*) runs from hits where not side group by all)
select ['Flat','M','D'][rule] as strategy,k,row_number() over v q,num,den,
(sum(runs) over v)::bigint as lower_n,(sum(runs) over v)::bigint as upper_n from deltas
window v as (partition by rule,k order by num/den,num,den)
order by 1,2,3) to '@C@-curves.parquet' (compression zstd);
