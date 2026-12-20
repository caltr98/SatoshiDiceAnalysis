create view summaries as
select 'reference' variant,* from 'reference_run/results/reference-BCH-summary.csv'
union all select 'without_recovered',* from 'results/without_recovered-summary.csv'
union all select 'censored',* from 'results/censored-summary.csv';
create view hits as
select 'reference' variant,* from 'reference_run/results/reference-BCH-targets.csv'
union all select 'without_recovered',* from 'results/without_recovered-targets.csv'
union all select 'censored',* from 'results/censored-targets.csv';
select checked(count(*)=306 and count(distinct(variant,rule,k))=306,'target grid') from hits;
select checked(count(*)=9 and count(distinct(variant,rule))=9,'headline counts') from summaries join hits
using(variant,rule,streaks,reached) where target=1;
copy (
select s.variant,s.rule,s.players,s.bets,s.streaks,s.wagered,s.result,100*s.result/s.wagered as return_pct,
 s.ahead,100*s.ahead/s.streaks as ahead_pct,s.reached,100*s.reached/s.streaks as reached_pct,
 t.at1,100*t.at1/s.streaks as at1_pct,t.before_raise
from summaries s join hits t using(variant,rule,streaks,reached)
where t.target=1 order by s.variant,s.rule
) to 'results/comparison.csv' (header);
