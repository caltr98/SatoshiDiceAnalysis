create macro tagged(pattern) as table
 select split_part(parse_filename(filename),'-',1) as ordering,
 split_part(parse_filename(filename),'-',2) as chain,* exclude(filename)
 from read_csv(pattern,filename=true);
create temp view matched as from tagged('results/*-*-summary.csv');
create temp view retained as from tagged('results/*-*-recovery.csv');
create temp view edges as from tagged('results/*-*-matches.csv');
create temp view ambiguity as from tagged('results/*-*-ambiguity.csv');
create temp view totals as from tagged('results/*-*-overlap.csv');
create temp view certs as from tagged('results/*-*-certification.csv');
create temp view targets as from tagged('results/*-*-targets.csv');
create temp view prior as select 'BTC' as chain,* from 'results/BTC-published.csv'
 union all select 'BCH',* from 'results/BCH-published.csv';
create temp view endpoint as select 'BTC' as chain,* from 'results/BTC-published-endpoints.csv'
 union all select 'BCH',* from 'results/BCH-published-endpoints.csv';
create macro strat(i) as ['Flat Betting','Martingale','D''Alembert'][i];
select checked(count(*)=18 and count(distinct(chain,ordering,rule))=18
 and countif(ordering<>scenario or streaks+unresolved+no_raise+missing_payments<>candidates
 or players>streaks or reached>streaks or ahead>streaks or bets<2*streaks)=0,'coverage') from matched;
select checked(count(*)=24 and count(distinct(chain,scenario,rule))=24,'published rows') from prior;
select checked(count(*)=18 and countif(new_bets<>m.bets or new_bets<>r.bets or
 old_bets<>p.bets or old_bets<>both_bets+removed or new_bets<>both_bets+added
 or mixed_odds_bets>added or verified_bets_in_uncertain_tx>added
 or tied_pairs_with_retained_link>pairs_with_retained_link or tied_pairs_with_retained_link>tied_after_cost
 or pairs_with_retained_link>multiple_maximum or multiple_maximum>multibet_pairs
 or multiple_maximum>linked_pairs or linked_pairs>pairs or streaks_with_tied_pair>m.streaks
 or streaks_with_mixed_odds_tx>m.streaks or streaks_with_uncertain_tx>m.streaks)=0,'coverage of recovered bets')
 from matched m join totals using(chain,ordering,rule)
 join retained r using(chain,ordering,rule) join edges using(chain,ordering,rule)
 join ambiguity using(chain,ordering,rule) join prior p using(chain,scenario,rule);
with counts as (
 select chain,ordering,rule,sum(streaks) n,
 sum(if(test<=3 and reference_raise,streaks,0)) yes_n,
 sum(if(test<=3 and not reference_raise,streaks,0)) no_n,
 sum(if(test>=4,streaks,0)) unresolved_n from certs group by all
)
select checked(count(*)=12 and countif(n<>candidates-missing_payments or yes_n<>streaks
 or no_n<>no_raise or unresolved_n<>unresolved)=0,'certification') from counts join matched using(chain,ordering,rule);
with steps as (
 select *,lag(reached) over(partition by chain,ordering,rule order by k) previous_reached from targets
)
select checked(count(*)=612 and count(distinct(chain,ordering,rule,k))=612
 and countif(t.reached>previous_reached or t.reached>t.streaks or t.streaks<>m.streaks
 or (target=1 and t.reached<>m.reached) or before_raise>t.reached or at1>at10 or at10>at100
 or at100>at1000 or at1000>t.reached)=0,'targets') from steps t join matched m using(chain,ordering,rule);
copy (
 with populations as (
  select 'published' as method,* from prior
  union all by name select 'matching' as method,* exclude(ordering,even_n,never_ahead,stopped_at_first_gain,median_capital_sats) from matched
 )
 select chain,scenario,method,strat(rule) as strategy,candidates,missing_payments,no_raise,unresolved,
 streaks,bets,players,wagered as wagered_usd,result as net_usd,100*result/wagered as return_pct,
 ahead,100*ahead/streaks as ahead_pct,reached,100*reached/streaks as target_pct
 from populations order by chain desc,rule,scenario,method
) to 'results/comparison.csv' (header);
copy (
 select chain,ordering,strat(rule) as strategy,streaks,r.bets as matched_bets,
 old_bets as published_bets,both_bets,added,removed,mixed_odds_bets,streaks_with_mixed_odds_tx,
 verified_bets_in_uncertain_tx,streaks_with_uncertain_tx,pairs,multibet_pairs,linked_pairs,
 multiple_maximum,tied_after_cost,pairs_with_retained_link,tied_pairs_with_retained_link,
 streaks_with_tied_pair,links,same_address
 from matched join totals using(chain,ordering,rule) join retained r using(chain,ordering,rule)
 join edges using(chain,ordering,rule) join ambiguity using(chain,ordering,rule)
 order by chain desc,rule,ordering
) to 'results/recovery.csv' (header);
copy (
 select t.chain,ordering,strat(t.rule) as strategy,t.k,target,t.streaks,t.reached,t.at1,t.at10,t.at100,t.at1000,
 if(t.rule=1,null,t.before_raise) as before_first_raise,
 if(ordering='reference',p.streaks,null) as published_streaks,e.reached as published_reached,
 e.at1 as published_at1,e.at10 as published_at10,e.at100 as published_at100,e.at1000 as published_at1000
 from targets t join prior p on t.chain=p.chain and t.rule=p.rule and t.ordering=p.scenario
 left join endpoint e on t.chain=e.chain and t.rule=e.rule and t.k=e.k and t.ordering='reference'
 order by t.chain desc,t.rule,ordering,t.k
) to 'results/targets.csv' (header);
select checked(count(*)=612 and count(published_streaks)=204 and count(published_reached)=204,'target comparison')
 from 'results/targets.csv';
