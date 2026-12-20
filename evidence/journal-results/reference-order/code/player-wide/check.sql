-- Reconstruct the level from cumulative losses minus wins reflected at one.
create temp table audit as
with ordered as (
 select s.rule,s.whole_key,s.position,s.b,s.y,z.n,z.d,s.gaps,
 lag(s.b) over w prior_b,lag(s.y) over w prior_y,lag(z.n) over w pn,lag(z.d) over w pd,
 first_value(s.b) over w opening_b,first_value(z.n) over w num,first_value(z.d) over w den,
 coalesce(sum(if(s.y=0,1,-1)) over (partition by s.rule,s.whole_key order by s.position
 rows between unbounded preceding and 1 preceding),0) as delta
 from '@C@-members.parquet' s join '@C@-nodes.parquet' z using(token,game)
 window w as(partition by s.rule,s.whole_key order by s.position)
), levels as (
 select *,1+delta-min(delta) over (partition by rule,whole_key order by position) as level
 from ordered
), compare as (
 select *,case when rule=1 then prior_b::hugeint
 when rule=2 and prior_y=0 then prior_b::hugeint*pn*d
 when rule=2 then opening_b else level*opening_b*(num-den)*d end as prescribed,
 b::hugeint*case when rule=2 and prior_y=0 then pd::hugeint*(n-d)
 when rule=3 then den::hugeint*(n-d) else 1 end as actual from levels
)
select rule,whole_key,gaps,count(*) as steps,countif(num::hugeint*d<>n::hugeint*den) changed_odds,
 countif(position>1 and (actual is null or prescribed is null or actual*100<95*prescribed or actual*100>105*prescribed)) outside_band,
 min(b) low,max(b) high,bool_or(prior_y=0 and b>prior_b) raised
 from compare group by all;
copy (select false side,rule,sum(steps) steps,sum(changed_odds) changed_odds,sum(outside_band) outside_band
 from audit group by rule order by rule) to '@C@-bands.csv' (header);
select checked(sum(outside_band)=0 and sum(steps)=(select count(*) from '@C@-members.parquet'),
 'stake transition or coverage') from audit;
select checked(countif(rule=3 and changed_odds=0 and (not raised or high*105<190*low))=0,
 'constant multiplier D Alembert raise') from audit;
copy (select rule,count(*) streaks,countif(changed_odds>0) switched from audit where gaps=0
 group by rule order by rule) to '@C@-switches.csv' (header);
