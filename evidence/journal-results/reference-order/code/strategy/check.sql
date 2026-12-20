-- Membership under the chosen reference order cannot skip an actor or
-- address step. Compare paid per-bet stakes to the exact prescribed ratios.
create temp view checked_steps as
with all_steps as (select false side,* from '@C@-members.parquet' union all
 select true side,* from '@C@-parallel-members.parquet'),
ordered as (
 select s.side,s.rule,s.whole_key,s.position,s.b,s.y,z.n,z.d,s.seq,
 lag(s.b) over w prior_b,lag(s.y) over w prior_y,first_value(s.b) over w opening_b,
 first_value(z.n) over w num, first_value(z.d) over w den,
 coalesce(sum(if(s.y=0,1,-1)) over (partition by s.side,s.rule,s.whole_key order by s.position rows between unbounded preceding and 1 preceding),0) as delta
 from all_steps s join '@C@-nodes.parquet' z on s.token=z.token and (s.side or s.rule=1)=(z.game<>0)
 window w as(partition by s.side,s.rule,s.whole_key order by s.position)
), rules as (
 select *,1+delta-min(delta) over (partition by side,rule,whole_key order by position) as level
 from ordered), compare as (
 select *,case when rule=1 then prior_b::hugeint when rule=2 and prior_y=0 then prior_b::hugeint*n
 when rule=2 then opening_b else level*opening_b end as prescribed,
 b::hugeint*if(rule=2 and prior_y=0,n-d,1) as actual from rules)
select side,rule,count(*) as steps,countif(num<>n or den<>d) changed_odds,
 countif(position>1 and (actual*100<95*prescribed or actual*100>105*prescribed)) outside_band
 from compare group by side,rule;
create temp table verification as from checked_steps;
copy (from verification order by side,rule) to '@C@-bands.csv' (header);
select checked(sum(changed_odds+outside_band)=0 and sum(steps)=
 ((select count(*) from '@C@-members.parquet')+(select count(*) from '@C@-parallel-members.parquet')),'stake transition or coverage') from verification;
