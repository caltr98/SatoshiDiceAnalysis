-- Run from review-12/sensitivity within the public release.
create macro require_check(ok,msg) as if(coalesce(ok,false),true,error(msg));
create view all_cases as
select 'reference' variant,* from '../../results/matching/reference-BCH-summary.csv'
union all select 'without_recovered',* from 'results/without_recovered-summary.csv'
union all select 'censored',* from 'results/censored-summary.csv';
create view all_targets as
select 'reference' variant,* from '../../results/matching/reference-BCH-targets.csv'
union all select 'without_recovered',* from 'results/without_recovered-targets.csv'
union all select 'censored',* from 'results/censored-targets.csv';
create view removed as from 'results/*-removed.csv';
select require_check(count(*)=2 and bool_and(tip=980113 and delay_blocks>0 and affected_players<=affected_transactions
 and affected_transactions<=removed_outputs and removed_outputs>=removed_inputs)
 and countif(variant='without_recovered' and removed_outputs=14507)=1
 and countif(variant='censored' and first_block>tip-delay_blocks and last_block<=tip
 and retained_siblings=0)=1,'cohort') from removed;
select require_check(count(*)=9 and count(distinct(variant,rule))=9 and bool_and(
 candidates=streaks+missing_payments+no_raise+unresolved and 2*streaks<=bets
 and players<=streaks and reached<=streaks and ahead<=streaks),'accounting') from all_cases;
select require_check(count(*)=306 and count(distinct(t.variant,t.rule,t.k))=306 and
 bool_and(t.at1<=t.at10 and t.at10<=t.at100 and t.at100<=t.at1000 and t.at1000<=t.reached
 and t.reached<=t.streaks and (t.target<>1 or t.reached=s.reached)
 and (t.target<>0 or t.reached=s.streaks-s.never_ahead)),'targets') from all_targets t
 join all_cases s using(variant,rule,streaks);
select require_check(count(*)=9 and bool_and(100*c.result/c.wagered=c.return_pct and
 100*c.ahead/c.streaks=c.ahead_pct and 100*c.reached/c.streaks=c.reached_pct
 and 100*c.at1/c.streaks=c.at1_pct),'comparison')
from 'results/comparison.csv' c join all_cases s
 using(variant,rule,players,bets,streaks,wagered,result,ahead,reached)
 join all_targets t using(variant,rule,streaks,reached,at1,before_raise) where t.target=1;
create view stability as
select 'without_recovered' variant,* from 'results/without_recovered-stability.csv'
union all select 'censored',* from 'results/censored-stability.csv';
select require_check(count(*)=6 and bool_and(s.identical_streaks+s.lost_histories=r.streaks
 and s.identical_streaks+s.new_histories=a.streaks
 and s.directly_hit_streaks<=s.lost_histories and s.directly_hit_players<=s.players_with_changed_histories
 and s.players_with_changed_histories<=d.affected_players
 and s.directly_removed_bets<=d.removed_inputs),'histories')
from stability s join all_cases a using(variant,rule)
 join removed d using(variant)
 join all_cases r on r.rule=s.rule and r.variant='reference';
