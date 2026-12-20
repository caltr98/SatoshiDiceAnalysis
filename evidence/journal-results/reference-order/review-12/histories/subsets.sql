create temp table evaluations as
select k.rule,k.whole_key,k.actor,k.n,k.net,k.priced_stake,k.priced_net,k.first_net,
 i.mixed,i.mapped,i.custodial,i.rank_n,i.actors,i.turnover,
 t.direct,t.earlier,t.payout_spent,t.strict_raise,t.supported,
 h.whole_key is not null as reached,coalesce(h.required<=h.opening,false) as at1
from kept k join 'scratch/@C@-identity.parquet' i using(rule,actor)
left join 'scratch/@C@-timing.parquet' t using(rule,whole_key)
left join (from hits where k=11) h using(rule,whole_key);
select checked(count(*)=(select count(*) from kept) and countif(rule>1 and strict_raise is null)=0
 and (select target from grid where k=11)=1,'selection coverage') from evaluations;
copy (select rule,mapped,mixed,custodial,count(distinct actor) as players,count(*) as streaks,
 sum(n) as bets,sum(priced_stake)/1e20 as wagered_usd,sum(priced_net)/1e20 as net_usd
 from evaluations group by all order by all) to 'results/@C@-labels.csv' (header);
-- Resolve the top 1% in each strategy by turnover rank, rounding up to a whole player.
create temp table subset_totals as
with ranked as (
 select *,unnest(['reference','omit_largest','omit_top1pct','omit_custodial','omit_mixed','omit_either',
 'strict_raise','earlier','direct','payout_spent','supported']) as variant,
 unnest([true,rank_n>1,rank_n>(actors+99)//100,not custodial,not mixed,not (custodial or mixed),
 strict_raise,earlier,direct,payout_spent,supported]) as included
 from evaluations)
select rule,variant,count(distinct actor) as all_players,count(*) as all_streaks,
 count(distinct actor) filter(included) as players,countif(included) as streaks,
 sum(n) filter(included) as bets,countif(included and net>0) as ahead,
 sum(priced_stake) filter(included) as stake,sum(priced_net) filter(included) as profit,
 sum(first_net) filter(included) as first_profit,countif(included and reached) as reached,countif(included and at1) as at1
from ranked where included is not null group by all;
select checked(count(*)=28 and countif(s.all_streaks<>p.streaks or s.all_players<>p.players
 or (s.variant='reference' and (s.reached<>t.reached or s.at1<>t.at1 or s.ahead<>p.ahead))
 or (s.variant='omit_top1pct' and s.all_players-s.players<>(s.all_players+99)//100))=0,'population and endpoints')
from subset_totals s join published p using(rule) join ticks t using(rule) where t.k=11;
copy (select rule,variant,players,all_players-players excluded_players,streaks,all_streaks-streaks excluded_streaks,bets,ahead,
 stake/1e20 as wagered_usd,profit/1e20 as net_usd,first_profit/1e20 as opening_net_usd,
 100*profit/stake as return_pct,reached,at1 from subset_totals order by 1,2)
 to 'results/@C@-subsets.csv' (header);
