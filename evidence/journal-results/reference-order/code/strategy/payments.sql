-- Reconstruct the same steps by joining outpoints. One transaction can
-- contribute multiple bets or belong to more than one strategy.
create view steps as select false side,* from '@C@-members.parquet' where gaps=0
 union all select true side,* from '@C@-parallel-members.parquet' where gaps=0;
create view kept as select false side,* from '@C@-kept.parquet'
 union all select true side,* from '@C@-parallel-kept.parquet';
create temp table lookup as select side,rule,whole_key,position,token,(rule=1 or side) by_address from steps;
create temp table identifiers as
select l.*,t.id from lookup l join '@C@-tokens.parquet' t on l.token=t.akey where not l.by_address
union all select l.*,t.id from lookup l join '@C@-tokens.parquet' t on l.token=t.fkey where l.by_address;
select checked(count(*)=count(distinct(side,rule,id)) and count(*)=(select sum(wagers) from kept),'duplicate wager') from identifiers;
copy identifiers to '@C@-outpoints.parquet' (compression zstd);
create temp table bets as
select i.*,e.actor,e.b,e.y,e.net,e.prob,e.h,e.pos,
 e.net::hugeint*e.price amount,e.b::hugeint*e.price volume,e.q::hugeint*e.price prize
from identifiers i join '../ledger/@C@-events.parquet' e using(id) where executed;
select checked(count(*)=(select count(*) from identifiers) and
 countif(amount is null or volume is null or net is null or b is null)=0,'bet payments') from bets;
create temp view results as
select side,rule,count(*) as bets,count(distinct id) as distinct_bets,count(y) as outcomes,avg(y) as observed,
 avg(prob) filter(y is not null) as expected,sum(volume)/1e20 as turnover_usd,sum(amount)/1e20 as net_usd,
 sum(prob*prize-volume) filter(y is not null)/1e20 expected_usd,
 sum((y-prob)*prize)/1e20 deviation_usd,sum(amount+volume-y*prize)/1e20 difference_usd,
 sum(amount) filter(position=1)/1e20 first_usd,sum(amount) filter(position>1)/1e20 later_usd,
 countif(prob is null or y is null or prize is null) incomplete_terms
from bets group by side,rule;
copy (select * exclude(side) from results where not side order by rule) to '@C@-payments.csv' (header);
copy (select * exclude(side) from results where side order by rule) to '@C@-parallel-payments.csv' (header);
copy (select sum(a.amount)/1e20 shared,count(*) bets, (select max(profit) from
 (select actor,sum(priced_net)/1e20 profit from kept where rule=2 and not side group by actor)) as max_m
 from bets a join bets b using(id) where a.rule=1 and b.rule=2 and not a.side and not b.side)
 to '@C@-overlap.csv' (header);
create temp table per_step as
select side,rule,whole_key,position,if(count(y)=count(*) and min(y)=max(y),min(y),-1) y,min(b) b,sum(b) cash,sum(net) gain,count(*) outputs,
 sum(volume) volume,sum(amount) amount,min(h) h,max(h) h_end,min(pos) pos,max(pos) pos_end,
 (min(b)<>max(b) or (rule<>1 and (min(y)<>max(y) or count(y)<>count(*)))) bad
 from bets group by side,rule,whole_key,position;
create temp table replay as
with trajectory as (select *,sum(gain) over w balance,lag(y) over w previous_result,lag(b) over w previous_stake
 from per_step window w as(partition by side,rule,whole_key order by position))
select side,rule,whole_key,count(*) n,sum(outputs) wagers,sum(gain) net,sum(cash) stake,
 sum(amount) priced_net,sum(volume) priced_stake,max(cash-balance+gain) capital,
 min(position) filter(balance>0) first_hit,
 bool_or(coalesce(previous_result=0 and b>previous_stake,false)) raised,bool_or(bad or h<>h_end or pos<>pos_end) bad
 from trajectory group by side,rule,whole_key;
create temp table comparisons as
select side,rule,count(*) streaks,countif(bad) bad_steps,
 countif(k.n<>r.n or k.wagers<>r.wagers or k.net<>r.net or k.stake<>r.stake or k.raised<>r.raised or
 k.capital<>r.capital or k.first_hit is distinct from r.first_hit or k.priced_net<>r.priced_net or k.priced_stake<>r.priced_stake or
 k.whole_key is null or r.whole_key is null) mismatches
 from kept k full join replay r using(side,rule,whole_key) group by all;
copy (from comparisons order by side,rule) to '@C@-qa.csv' (header);
select checked(sum(bad_steps+mismatches)=0,'independent outpoint replay') from comparisons;
