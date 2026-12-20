create view kept as select false side,* from '@C@-kept.parquet'
 union all select true side,* from '@C@-parallel-kept.parquet';
create temp view identifiers as from '@C@-outpoints.parquet' where rule=1;
create temp table bets as
select i.*,e.actor,e.b,e.y,e.net,e.prob,e.h,e.pos,
 e.net::hugeint*e.price amount,e.b::hugeint*e.price volume,e.q::hugeint*e.price prize
from identifiers i join '../ledger/@C@-events.parquet' e using(id) where executed;
select checked(count(*)=(select count(*) from identifiers) and
 countif(amount is null or volume is null or net is null or b is null)=0,'bet payments') from bets;
create temp table per_step as
select side,rule,whole_key,position,min(y) y,min(b) b,sum(b) cash,sum(net) gain,count(*) outputs,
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

copy (select k.rule,k.n<>r.n as size,k.wagers<>r.wagers as count_bets,k.net<>r.net as result,k.stake<>r.stake as turnover,k.raised<>r.raised as raise_diff,
 k.capital<>r.capital as capital,k.first_hit is distinct from r.first_hit as first_diff,k.priced_net<>r.priced_net as money,k.priced_stake<>r.priced_stake as stake_price,count(*) streaks
 from kept k join replay r using(side,rule,whole_key) group by all) to '@C@-flat-qa.csv' (header);