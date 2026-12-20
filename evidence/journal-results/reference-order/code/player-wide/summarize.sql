-- All sequences, including those with a missing payment, are accounted for.
create temp view members as from '@C@-candidates.parquet';
create temp table labels as select 2 as rule,* from '@C@-2.csv' union all select 3,* from '@C@-3.csv';
create temp table decisions as
with ordered as (
 select m.rule,m.whole_key,m.position,m.actor,m.gaps,m.b,m.y,m.gain,m.cash,m.outputs,e.price,
 sum(m.gain) over w balance,lag(m.b) over w prev_b,lag(m.y) over w prev_y
 from members m join '../ledger/@C@-events.parquet' e on m.token=e.id
 window w as (partition by m.rule,m.whole_key order by m.position)
), runs as (
 select rule,whole_key,actor,gaps,sum(outputs) bets,count(*) steps,
 sum(cash::hugeint*price) volume,sum(gain::hugeint*price) profit,
 sum(cash) stake,sum(gain) net,max(cash+gain-balance) capital,min(position) filter(balance>0) first_hit,
 sum(gain::hugeint*price) filter(position=1) first_net,max(balance) peak,max(cash) filter(position=1) opening,
 min(b) low,max(b) high,bool_or(coalesce(prev_y=0 and b>prev_b,false)) raised
 from ordered group by all
)
select r.*,c.reference_raise,c.test,case when gaps>0 then 'Missing'
 when rule=1 then 'Keep' when rule<>1 and c.test>=4 then 'Unresolved'
 when raised then 'Keep' else 'No' end decision
from runs r left join labels c using(rule,whole_key);
select checked(count(*)=count(distinct(rule,whole_key)) and sum(steps)=(select count(*) from members)
 and count(test)=(select count(*) from labels)
 and countif(rule<>1 and gaps=0 and (test is null or reference_raise<>raised))=0,
 'Incomplete membership or raise labels') from decisions;
copy (select rule,count(*) as candidates,countif(decision='No') as no_raise,
 countif(decision='Unresolved') as unresolved,countif(decision='Keep') as retained
 from decisions where rule<>1 and gaps=0 group by rule order by rule) to '@C@-selection.csv' (header);
create temp view summary as
with counts as (
 select rule,count(*) candidates,countif(decision='Missing') missing_payments,
 sum(if(decision='Missing',steps,0)) missing_steps,
 countif(decision='No') no_raise,countif(decision='Unresolved') unresolved
 from decisions group by rule
), retained as (
 select rule,count(*) streaks,sum(bets) bets,count(distinct actor) players,
 sum(volume)/1e20 wagered,sum(profit)/1e20 result,countif(net>0) ahead,
 countif(peak>=opening) reached
 from decisions where decision='Keep' group by rule
)
select * from counts join retained using(rule);
select checked(count(*)=3 and countif(candidates<>streaks+missing_payments+no_raise+unresolved
 or ahead>streaks or reached>streaks or wagered<=0)=0,'selection totals') from summary;
copy (from summary order by rule) to '@C@-comparison.csv' (header);
copy (select m.* from members m join decisions d using(rule,whole_key,actor)
 where d.decision='Keep' or m.rule=1) to '@C@-members.parquet' (compression zstd);

create temp view complete as select *,if(decision='Keep','Yes',decision) as label from decisions where gaps=0;
copy (select rule,count(*) streaks,
 (select count(*) from decisions d where d.rule=c.rule and d.gaps>0) missing_payments,
 sum(steps) steps,sum(bets) bets,count(distinct actor) players,countif(net>0) ahead,
 countif(net=0) even_n,countif(net<0) behind,sum(volume)/1e20 wagered,sum(profit)/1e20 result,
 median(capital) median_sats,countif(first_hit is null) no_gain,countif(first_hit=steps) stops,
 countif(first_hit<steps and net>0) positive,countif(first_hit<steps and net=0) as ties,
 countif(first_hit<steps and net<0) negative,sum(first_net)/1e20 first_usd,sum(profit-first_net)/1e20 later_usd
 from complete c group by rule order by rule) to '@C@-candidate-results.csv' (header);
copy (select rule,test,raised,count(*) streaks,min(steps) min_steps,max(steps) max_steps
 from complete where rule<>1 group by all order by all) to '@C@-certainty.csv' (header);
create temp view classifications as select rule,label,count(*) streaks,countif(net>0) ahead,
 sum(stake) wagered_sats,sum(net) net_sats,sum(volume)/1e20 wagered,
 sum(profit)/1e20 player_net,100*sum(profit)/sum(volume) roi from complete where rule<>1 group by all;
copy (select * exclude(rule) from classifications where rule=2 order by label) to '@C@-raises.csv' (header);
copy (select * exclude(rule) from classifications where rule=3 order by label) to '@C@-dalembert-raises.csv' (header);
