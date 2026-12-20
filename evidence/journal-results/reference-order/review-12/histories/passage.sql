-- The first qualifying raise, even if a later raise has better settlement evidence.
create temp table steps as select rule,whole_key,position,token,b,gain,
 lag(b) over w previous_stake, lag(y) over w previous_y, lag(token) over w predecessor
 from members where rule in (2,3) window w as(partition by rule,whole_key order by position);
create temp table raises as select rule,whole_key,position,predecessor,token,
 b::hugeint*100>previous_stake::hugeint*105 as strict_raise
 from steps where previous_y=0 and b>previous_stake;
copy raises to 'scratch/@C@-raises.parquet' (compression zstd);
create temp table firsts as select rule,whole_key,min(position) as first_raise from raises group by all;
select checked(count(*)=(select count(*) from kept where rule>1) and min(first_raise)>1,'incomplete raise coverage') from firsts;
create temp table phases as
 select s.rule,s.position>=f.first_raise as from_raise,count(*) bets,
 sum(s.b::hugeint*e.price) as staked,sum(s.gain::hugeint*e.price) as net
 from steps s join firsts f using(rule,whole_key) join events e on e.id=s.token group by all;
select checked(count(*)=2 and bool_and(ok),'before and after volumes') from (
 select k.rule,sum(k.priced_stake)=max(p.staked) and sum(k.priced_net)=max(p.net) and sum(k.n)=max(p.bets) ok
 from kept k join (select rule,sum(staked) staked,sum(net) net,sum(bets) bets from phases group by rule) p using(rule) group by k.rule);
copy (select rule,from_raise,bets,staked/1e20 wagered_usd,net/1e20 net_usd,100*net/staked return_pct
 from phases order by 1,2) to 'results/@C@-phases.csv' (header);
drop table steps;
create temp table crossings as
 select rule,k,required//gcd(required,opening) as num,opening//gcd(required,opening) as den,
 countif(position<first_raise) as early,countif(position>=first_raise) as later
 from hits join firsts using(rule,whole_key) group by all;
-- Supply every breakpoint in the published curves and both sides of the first raise.
create temp table curves as
 select rule,k,num,den,sum(early) over w2 as early,sum(later) over w2 as later
 from crossings window w2 as(partition by rule,k order by num/den,num,den);
select checked(count(*)=(select count(*) from curves)
 and count(*)=(select count(*) from '../../journal-matching/code/@C@-curves.parquet' where strategy in ('M','D'))
 and countif(upper_n<>early+later)=0,'curve verification')
 from curves join '../../journal-matching/code/@C@-curves.parquet' c using(k,num,den)
 where strategy=if(rule=2,'M','D');
copy (select rule,k,count(*) as distinct_ratios,max(early) as before_first_raise,max(later) as from_first_raise
 from curves group by all order by 1,2) to 'results/@C@-grid-checks.csv' (header);
copy (select rule,k,num,den,early,later from curves order by rule,k,num/den,num,den)
 to 'scratch/@C@-breakpoints.csv' (header);
create temp table budgets as
 select rule,k,target,capital,streaks,coalesce(sum(early) filter(capital is null or num::hugeint<=capital*den::hugeint),0) as before_first_raise,
 coalesce(sum(later) filter(capital is null or num::hugeint<=capital*den::hugeint),0) as from_first_raise,streaks-before_first_raise-from_first_raise as not_reached
 from (select rule,streaks from published where rule>1) cross join grid
 cross join (values(1),(10),(100),(1000),(null)) b(capital)
 left join crossings using(rule,k)
 group by rule,k,target,capital,streaks;
select checked(count(*)=340 and countif(not_reached<0 or streaks-not_reached<>
 case capital when 1 then at1 when 10 then at10 when 100 then at100 when 1000 then at1000 else reached end)=0,'target mismatch')
 from budgets join ticks using(rule,k);
copy (from budgets order by rule,k,capital) to 'results/@C@-passage.csv' (header);
