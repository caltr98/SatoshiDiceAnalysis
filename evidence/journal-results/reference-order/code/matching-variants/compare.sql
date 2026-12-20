-- Aggregate-only checks, run independently of the input ledger.
create macro collect(pattern) as table
 select split_part(parse_filename(filename),'-',1) as variant,
 split_part(parse_filename(filename),'-',2) as ordering,
 split_part(parse_filename(filename),'-',3) as chain,* exclude(filename)
 from read_csv(pattern,filename=true);
create temp view results as from collect('results/*-*-*-summary.csv');
create temp view matches as from collect('results/*-*-*-matches.csv');
create temp view comparison as from collect('results/*-*-*-links.csv');
create temp view recovery as from collect('results/*-*-*-recovery.csv');
create temp view endpoints as from collect('results/*-*-*-targets.csv');
create temp view checks as from collect('results/*-*-*-certification.csv');
create temp view flags as from collect('results/*-*-*-ambiguity.csv');
create temp view previous as from 'results/published.csv';
create macro strat(i) as ['Flat Betting','Martingale','D''Alembert'][i];

select checked(count(*)=72 and count(distinct(variant,ordering,chain,rule))=72
 and countif(ordering<>scenario or variant not in ('original','reverse','hash','accuracy')
 or ordering not in ('reference','latest','shuffled') or chain not in ('BTC','BCH')
 or rule not between 1 and 3 or streaks+unresolved+no_raise+missing_payments<>candidates
 or ahead>streaks or reached>streaks or bets<2*streaks)=0,'coverage') from results;
select checked(count(*)=54 and countif(a.old_bets<>o.bets or a.old_links<>m.links or
 a.old_streaks<>o.streaks or a.new_bets<>v.bets or a.new_links<>n.links or a.new_streaks<>v.streaks
 or common_bets>least(old_bets,new_bets) or common_links>least(old_links,new_links)
 or common_kept_links>least(old_kept_links,new_kept_links)
 or identical_streaks>least(old_streaks,new_streaks)
 or (a.rule=1 and (m.links<>n.links or n.linked_pairs<>m.linked_pairs or n.multiple_maximum<>m.multiple_maximum))
 or (a.rule=1 and a.variant<>'accuracy' and n.same_address<>m.same_address))=0,'link or baseline mismatch')
from comparison a join results v using(variant,ordering,chain,rule)
join matches n using(variant,ordering,chain,rule)
join (from results where variant='original') o using(ordering,chain,rule)
join (from matches where variant='original') m using(ordering,chain,rule);
with counts as (
 select variant,chain,ordering,rule,sum(streaks) n,
 sum(if(test<=3 and reference_raise,streaks,0)) yes_n,
 sum(if(test<=3 and not reference_raise,streaks,0)) no_n,
 sum(if(test>=4,streaks,0)) unresolved_n from checks group by all
)
select checked(count(*)=48 and countif(n<>candidates-missing_payments or yes_n<>streaks
 or no_n<>no_raise or unresolved_n<>unresolved)=0,'certification') from counts join results using(variant,chain,ordering,rule);
select checked(count(*)=72 and countif(tied_pairs_with_retained_link>pairs_with_retained_link
 or pairs_with_retained_link>multiple_maximum or tied_pairs_with_retained_link>tied_after_cost
 or tied_after_cost>multiple_maximum or multiple_maximum>multibet_pairs or linked_pairs>pairs
 or streaks_with_tied_pair>streaks or streaks_with_mixed_odds_tx>streaks)=0,'ambiguity or recovery')
from matches join flags using(variant,chain,ordering,rule)
join recovery using(variant,chain,ordering,rule) join results using(variant,chain,ordering,rule,bets);
with ordered as (
 select *,lag(reached) over(partition by variant,chain,ordering,rule order by k) previous_reached from endpoints
)
select checked(count(*)=2448 and count(distinct(variant,chain,ordering,rule,k))=2448
 and countif(t.reached>previous_reached or t.reached>t.streaks or t.streaks<>r.streaks
 or (target=1 and t.reached<>r.reached) or before_raise>t.reached or at1>at10 or at10>at100
 or at100>at1000 or at1000>t.reached)=0,'target mismatch')
 from ordered t join results r using(variant,chain,ordering,rule);
copy (select chain,ordering,variant,strat(rule) strategy,r.candidates,r.missing_payments,r.no_raise,r.unresolved,
 r.streaks,bets,players,r.wagered wagered_usd,r.result net_usd,100*r.result/r.wagered as return_pct,
 ahead,100*ahead/r.streaks as ahead_pct,r.reached,100*r.reached/r.streaks as target_pct,at1,
 100*at1/r.streaks as at1_pct,if(rule=1,null,before_raise) as before_first_raise,
 p.streaks as published_streaks,100*p.result/p.wagered as published_return_pct
 from results r join endpoints t using(variant,chain,ordering,rule)
 join (select chain,scenario as ordering,rule,streaks,result,wagered from previous) p using(chain,ordering,rule)
 where target=1 order by chain desc,rule,ordering,variant) to 'results/comparison.csv' (header);
copy (select chain,ordering,variant,strat(rule) strategy,old_links,new_links,common_links,
 old_kept_links,new_kept_links,common_kept_links,old_streaks,new_streaks,identical_streaks,
 old_bets,new_bets,common_bets,new_bets-common_bets added,old_bets-common_bets removed
 from comparison order by chain desc,rule,ordering,variant) to 'results/membership.csv' (header);
copy (select chain,ordering,variant,strat(rule) strategy,k,target,streaks,reached,at1,at10,at100,at1000,
 if(rule=1,null,before_raise) as before_first_raise from endpoints order by chain desc,rule,ordering,variant,k)
 to 'results/targets.csv' (header);
copy (select chain,ordering,variant,strat(rule) strategy,pairs,multibet_pairs,linked_pairs,multiple_maximum,
 tied_after_cost,tied_pairs_with_retained_link,streaks_with_tied_pair,streaks_with_mixed_odds_tx,
 mixed_odds_bets,verified_bets_in_uncertain_tx,streaks_with_uncertain_tx
 from matches join flags using(variant,chain,ordering,rule) join recovery using(variant,chain,ordering,rule)
 order by chain desc,rule,ordering,variant) to 'results/ambiguity.csv' (header);
