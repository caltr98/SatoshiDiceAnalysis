-- Use one balance and one opening stake per progression.
create temp view members as from '@P@-members.parquet';
create temp table labels as select 2 as rule,* from '@P@-2.csv' union all select 3,* from '@P@-3.csv';
create temp table path as
with positions as (
 select rule,whole_key,position,actor,b,y,net,price,
 sum(net) over w balance,lag(b) over w pb,lag(y) over w py,first_value(b) over w opening
 from members where gaps=0 window w as(partition by rule,whole_key order by position)
)
select *,max(b+net-balance) over w required,
 greatest(0,max(balance) over(partition by rule,whole_key order by position rows between unbounded preceding and 1 preceding)) previous_peak
 from positions window w as(partition by rule,whole_key order by position);
create temp table decisions as
with stats as (
 select rule,whole_key,actor,count(*) bets, max(opening) opening,max(required) capital,max(balance) peak,
 sum(b::hugeint*price) volume,sum(net::hugeint*price) result,sum(net) net,
 min(position) filter(balance>0) first_gain,min(position) filter(py=0 and b>pb) first_raise
 from path group by all
)
select s.*,l.reference_raise,l.test,
 case when rule=1 then 'Keep' when test>=4 then 'Unresolved' when first_raise is null then 'No' else 'Keep' end decision
 from stats s left join labels l using(rule,whole_key);
select checked(count(*)=count(distinct(rule,whole_key)) and count(test)=(select count(*) from labels)
 and countif(bets<2 or capital<opening or volume is null or result is null or volume<=0
 or (rule>1 and (test is null or test not between 1 and 5 or reference_raise<>(first_raise is not null))))=0,
 'raise coverage, pricing or capital') from decisions;
copy (select rule,whole_key,first_raise,first_gain,decision from decisions)
 to '@P@-decisions.parquet' (compression zstd);
copy (select rule,test,reference_raise,count(*) streaks,min(bets) shortest,max(bets) longest from decisions
 where rule>1 group by all order by all) to 'results/@S@-@C@-certification.csv' (header);
create temp view kept as from decisions where decision='Keep';
create temp table summary as
with all_runs as (
 select rule,count(distinct whole_key) candidates,count(distinct whole_key) filter(gaps>0) missing_payments,
 countif(gaps>0) missing_steps from members group by rule
), selection as (
 select rule,countif(decision='No') no_raise,countif(decision='Unresolved') unresolved from decisions group by rule
), stats as (
 select rule,count(*) as streaks,sum(bets) bets,count(distinct actor) players,
 sum(volume)/1e20 wagered,sum(result)/1e20 result,countif(net>0) ahead,countif(peak>=opening) reached,
 countif(net=0) even_n,countif(first_gain is null) never_ahead,countif(first_gain=bets) stopped_at_first_gain,
 median(capital) median_capital_sats
 from kept group by rule
)
select '@S@' scenario,* from all_runs join selection using(rule) join stats using(rule);
select checked(count(*)=3 and countif(candidates<>streaks+missing_payments+no_raise+unresolved
 or ahead>streaks or reached>streaks or bets<2*streaks)=0,'selection') from summary;
copy (from summary order by rule) to 'results/@S@-@C@-summary.csv' (header);
create temp table grid as select row_number() over(order by scaled)-1 k,scaled,target
 from 'baseline/trajectory-bounds-20261216/@C@/grid.csv';
select checked(count(*)=34 and min(scaled)=0 and max(scaled)=100000000000000,'grid') from grid;
create temp table peaks as select rule,whole_key,position,opening,required,balance,previous_peak
 from path semi join kept using(rule,whole_key) where balance>previous_peak;
drop table path;
create temp table hits as select rule,whole_key,position,opening,required,k from peaks cross join grid
 where (k=0 and previous_peak=0) or (k>0 and previous_peak*1000000000000<scaled::hugeint*opening
 and balance*1000000000000>=scaled::hugeint*opening);
select checked(count(*)=count(distinct(rule,whole_key,k)) and countif(required<opening or required>capital
 or position>bets or (k=0 and position is distinct from first_gain))=0,'first passage') from hits join kept using(rule,whole_key,opening);
create temp table targets as
select s.rule,g.k,g.target,s.streaks,count(h.position) reached,countif(required<=opening) at1,
 countif(required<=10*opening) at10,countif(required<=100*opening) at100,countif(required<=1000*opening) at1000,
 countif(h.position<first_raise) before_raise
 from (select rule,streaks from summary) s cross join grid g left join
 (select hits.*,first_raise from hits join kept using(rule,whole_key,opening)) h
 on s.rule=h.rule and g.k=h.k group by all;
select checked(count(*)=102 and countif((target=1 and t.reached<>s.reached)
 or (target=0 and t.reached<>s.streaks-s.never_ahead) or t.reached>s.streaks
 or at1>at10 or at10>at100 or at100>at1000 or at1000>t.reached)=0,'targets') from targets t join summary s using(rule);
copy (from targets order by rule,k) to 'results/@S@-@C@-targets.csv' (header);
