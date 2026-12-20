create temp view members as
select false as side,* from '@C@-members.parquet' union all
select true as side,* from '@C@-parallel-members.parquet';
create temp table steps as
with gains as (
 select *,sum(gain) over w as balance,
 lag(y) over w as prev_y,lag(b) over w as prev_b,
 first_value(cash) over w as opening
 from members where gaps=0 window w as (partition by side,rule,whole_key order by position))
select *,max(cash+gain-balance) over w as required,
 greatest(0,max(balance) over (partition by side,rule,whole_key order by position
 rows between unbounded preceding and 1 preceding)) as prior_peak
 from gains window w as (partition by side,rule,whole_key order by position);
create temp table kept as
select side,rule,actor,whole_key,game,count(*) n,max(h)-min(h) span,
 min(arank) first_rank,max(arank) last_rank,min(seq) lo,max(seq) hi,
 sum(outputs) wagers,sum(cash) stake,sum(gain) net,max(required) capital,
 min(opening) opening,max(balance) peak,min(position) filter(balance>0) first_hit,
 bool_or(coalesce(prev_y=0 and b>prev_b,false)) raised,
 sum(usd_stake) as priced_stake,sum(usd_net) as priced_net,
 sum(usd_net) filter(position=1) as first_net,sum(usd_net) filter(position>1) as later_net,
 sum(usd_stake)/1e20 as stake_usd,sum(usd_net)/1e20 as net_usd,
 sum(usd_net) filter(position=1)/1e20 as first_usd,sum(usd_net) filter(position>1)/1e20 as later_usd
from steps group by all;
copy (select side,rule,count(*),countif(capital<opening),countif(n<2),countif(first_net+later_net<>priced_net),countif(first_hit is null and net>0),countif(first_hit=n and net<=0),countif(first_net is null or later_net is null) from kept group by all) to '@C@-diagnose.csv' (header);
copy (select * from kept where capital<opening or n<2 or first_net+later_net<>priced_net or first_hit is null and net>0 or first_hit=n and net<=0) to '@C@-bad.parquet';
