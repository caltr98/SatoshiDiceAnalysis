-- Match the whole-streak Martingale comparison for the primary D'Alembert detector.
-- A step may cover several bets. Compare the common stake per bet and price all outputs.
create temp table retained as
select * from '@C@-kept.parquet' where rule=3;

create temp table actual as
select o.whole_key, o.position, min(e.b) as b, min(e.y) as y,
       count(*) as outputs, sum(e.b) as stake, sum(e.net) as net,
       sum(e.b::hugeint * e.price) as priced_stake, sum(e.net::hugeint * e.price) as priced_net,
       countif(e.b is null or e.b<=0 or e.y is null or e.y not in (0,1)
          or e.net is null or e.price is null or not e.executed) as missing,
       min(e.b)<>max(e.b) or min(e.y)<>max(e.y) as mixed
from '@C@-outpoints.parquet' o left join '../ledger/@C@-events.parquet' e using(id)
where not o.side and o.rule=3 group by o.whole_key, o.position;

select checked(countif(missing<>0 or mixed)=0,'Bad D Alembert step') from actual;

-- Check the strict raise directly, using a lead from the losing step.
-- Also check that all original steps satisfy the prescribed levels.
create temp table replay as
with ordered as (
    select *, lead(b) over w as next_b, first_value(b) over w as opening,
        coalesce(sum(if(y=0,1,-1)) over (partition by whole_key order by position
          rows between unbounded preceding and 1 preceding),0) as delta
    from actual window w as (partition by whole_key order by position)
), levels as (
    select *, 1+delta-min(delta) over (partition by whole_key order by position) as level
    from ordered
)
select whole_key, count(*) as n, sum(outputs) as wagers, sum(stake) as stake, sum(net) as net,
       sum(priced_stake) as priced_stake, sum(priced_net) as priced_net,
       countif(y=0 and next_b>b)>0 as raised, countif(y=0 and next_b is not null)>0 as continued_loss,
       95::hugeint*max(b)>105::hugeint*min(b) as wide_range,
       countif(100::hugeint*b not between 95*level*opening and 105*level*opening) as invalid,
       min(position)=1 and max(position)=count(*) as consecutive
from levels group by whole_key;

-- Until the first nonterminal loss all stakes are within 5% of the opening stake.
-- After that loss the target doubles. The ratio of largest to smallest stake
-- distinguishes the two cases using only the members, independent of order.
select checked(count(*)>0 and countif(invalid<>0 or not consecutive or n<2
   or raised<>continued_loss or raised<>wide_range)=0,'D Alembert raise certificate') from replay;

select checked(count(*)=count(distinct k.whole_key) and countif(
     r.whole_key is null or k.whole_key is null or r.raised is distinct from k.raised
     or r.n<>k.n or r.wagers<>k.wagers or r.stake<>k.stake or r.net<>k.net
     or r.priced_stake<>k.priced_stake or r.priced_net<>k.priced_net)=0,
     'D Alembert streak, raise or price mismatch')
from retained k full join replay r using(whole_key);

copy (select if(raised,'Yes','No') as label, count(*) as streaks, countif(net>0) as ahead,
       sum(stake) as wagered_sats, sum(net) as net_sats, sum(priced_stake)/1e20 as wagered,
       sum(priced_net)/1e20 as player_net, 100.*sum(priced_net)/sum(priced_stake) as roi
from retained group by all order by label)
to '../qa/@C@-dalembert-raises.csv' (header);
