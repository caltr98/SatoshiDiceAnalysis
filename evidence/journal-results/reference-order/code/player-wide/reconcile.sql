-- Independently locate the first qualifying step for each of the 34 targets.
create temp view selected as from '@C@-kept.parquet';
select checked(count(*)=count(distinct(rule,whole_key)) and countif(
 n<2 or capital<opening or stake<opening or (rule<>1 and not raised))=0,
 'Duplicate or invalid streak') from selected;
create temp view hits as from '@C@-hits.parquet' where not side;
create temp table first_passage as
with balances as (
 select m.rule,m.whole_key,m.position,k.opening,m.cash,m.gain,
 sum(m.gain) over(partition by m.rule,m.whole_key order by m.position) balance
 from '@C@-members.parquet' m join selected k using(rule,whole_key)
), paths as (
 select *,max(cash+gain-balance) over(partition by rule,whole_key order by position) required from balances
), grid as (
 select row_number() over(order by scaled)-1 k,scaled from '../baseline/trajectory-bounds-20261216/@C@/grid.csv'
)
select rule,whole_key,k,opening,min(position) as position,min(required) as required
from paths cross join grid where balance>0 and balance*1000000000000>=scaled::hugeint*opening
group by all;
select checked(count(*)=0,'first passage disagreement') from first_passage f
 full join hits h using(rule,whole_key,k,opening,position,required) where f.k is null or h.k is null;
select checked(count(*)=count(distinct(rule,whole_key,k)) and countif(
 required is null or required<opening or position is null or k not between 0 and 33)=0,
 'Duplicate or invalid first passage') from hits;
select checked(count(*)=3 and countif(s.bets<>p.bets or s.streaks<>q.streaks
 or round(s.result,2)<>round(p.net_usd,2) or round(s.wagered,2)<>round(p.turnover_usd,2)
 or round(p.expected_usd+p.deviation_usd+p.difference_usd,2)<>round(p.net_usd,2)
 or p.incomplete_terms<>0)=0,'Payment totals differ')
from '@C@-streaks.csv' s join '@C@-payments.csv' p using(rule)
join '@C@-qa.csv' q using(rule) where not q.side;
select checked(count(*)=3 and countif(round(c.result-s.result,2)<>0 or round(c.wagered-s.wagered,2)<>0
 or c.streaks<>s.streaks or c.ahead<>s.ahead or c.bets<>s.bets or c.reached<>t.hits)=0,
 'sensitivity disagrees with main analysis')
from '@C@-comparison.csv' c join '@C@-streaks.csv' s using(rule)
join '@C@-targets.csv' t using(rule) join '@C@-grid.csv' g using(k) where not t.side and g.target=1;
