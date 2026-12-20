-- Select whole primary streaks before computing any step or bet statistics.
-- The native Martingale check may mark a reference-order raise unresolved.
create temp table candidates as
select k.*, case when rule=1 then 'Flat' when rule=2 then m.label
                 when rule=3 then if(k.raised,'Yes','No') end as decision
from '../candidate/strategy/@C@-kept.parquet' k
left join (select 2 as rule,whole_key,actor,label from '../candidate/raises/@C@-labels.parquet') m
  using(rule,whole_key,actor);

select checked(count(*)=count(distinct(rule,whole_key)) and count(decision)=count(*)
 and countif(raised is null or (decision in ('Yes','No') and raised<>(decision='Yes')))=0
 and countif(rule=2)=(select count(*) from '../candidate/raises/@C@-labels.parquet'),
 'Incomplete or inconsistent raise classification') from candidates;

create temp view audit as
select rule,decision as label,count(*) streaks,countif(net>0) ahead,
 sum(stake) wagered_sats,sum(net) net_sats,sum(priced_stake)/1e20 wagered,sum(priced_net)/1e20 player_net
from candidates where rule in (2,3) group by all;

with prior as (
 select 2 as rule,* from '../candidate/qa/@C@-raises.csv'
 union all select 3,* from read_csv('../candidate/qa/@C@-dalembert-raises.csv',types={'label':'VARCHAR'})
)
select checked(count(*)=5 and countif(a.streaks is null or p.streaks is null
 or a.streaks<>p.streaks or a.ahead<>p.ahead or a.wagered_sats<>p.wagered_sats or a.net_sats<>p.net_sats
 or a.wagered<>p.wagered or a.player_net<>p.player_net)=0,'Candidate totals differ from raise audit')
from audit a full join prior p using(rule,label);

copy (select rule,count(*) as candidates,countif(decision='No') as no_raise,
 countif(decision='Unresolved') as unresolved,countif(decision='Yes') as retained
 from candidates where rule in (2,3) group by rule order by rule) to '@C@-selection.csv' (header);

-- Keep the incomplete Flat memberships so the existing payment exclusion is counted once.
copy (select m.* from '../candidate/strategy/@C@-members.parquet' m
 left join candidates c using(rule,whole_key,actor)
 where m.rule=1 or c.decision='Yes') to '@C@-members.parquet' (compression zstd);
