-- Run from review-12/histories with DuckDB. Only public aggregates are needed.
set threads=2;
set memory_limit='4GB';
create macro checked(ok,msg) as if(coalesce(ok,false),true,error(msg));
create macro ticker(f) as regexp_extract(f,'(BTC|BCH)-',1);
create macro cents(x) as round(x,2);

create view original as select ticker(filename) as chain,* exclude(filename)
 from read_csv('../../results/individual/*-streaks.csv',filename=true);
create view targets as select ticker(filename) as chain,* exclude(filename)
 from read_csv('../../results/matching/reference-*-targets.csv',filename=true);
create view summaries as select ticker(filename) as chain,* exclude(filename)
 from read_csv('results/*-subsets.csv',filename=true);
create view grids as select ticker(filename) as chain,* exclude(filename)
 from read_csv('results/*-grid-checks.csv',filename=true);
create view passages as select ticker(filename) as chain,* exclude(filename)
 from read_csv('results/*-passage.csv',filename=true);

select checked(count(*)=680 and count(distinct(p.chain,p.rule,p.k,coalesce(capital,0)))=680
 and bool_and(p.streaks=t.streaks and p.target=t.target and least(p.before_first_raise,p.from_first_raise,p.not_reached)>=0
 and p.before_first_raise+p.from_first_raise=p.streaks-p.not_reached
 and p.streaks-p.not_reached=(case capital when 1 then at1 when 10 then at10 when 100 then at100 when 1000 then at1000 else reached end)
 and (capital is not null or p.before_first_raise=t.before_raise)), 'first hits versus published targets')
from passages p join targets t using(chain,rule,k);

select checked(count(*)=136 and bool_and(g.distinct_ratios>0 and g.before_first_raise=t.before_raise
 and g.from_first_raise=t.reached-t.before_raise),'full curve endpoints')
from grids g join targets t using(chain,rule,k);

select checked(count(*)=4 and bool_and(p.bets=o.bets and cents(p.net)=cents(o.result)
 and cents(p.volume)=cents(o.wagered) and p.phases=2),'phase amounts')
from (select ticker(filename) as chain,rule,sum(bets) bets,sum(net_usd) net,sum(wagered_usd) volume,
 count(distinct from_raise) phases from read_csv('results/*-phases.csv',filename=true) group by all) p
join original o using(chain,rule);

select checked(count(*)=56 and count(distinct(s.chain,s.rule,s.variant))=56
 and bool_and(s.streaks+s.excluded_streaks=o.streaks and s.players+s.excluded_players=o.players
 and s.at1<=s.reached and s.reached<=s.streaks and s.ahead<=s.streaks and s.players<=s.streaks
 and (s.variant<>'reference' or (s.streaks=o.streaks and cents(s.wagered_usd)=cents(o.wagered)
 and cents(s.net_usd)=cents(o.result) and s.ahead=o.ahead and s.at1=t.at1 and s.reached=t.reached))
 and (s.variant<>'omit_top1pct' or s.excluded_players=(o.players+99)//100)
 and (s.variant<>'omit_largest' or s.excluded_players=1)),'subset accounting')
from summaries s join original o using(chain,rule) join targets t using(chain,rule) where t.k=11;

select checked(count(*)=6 and bool_and(a.streaks=o.streaks and a.players=o.players
 and a.excluded=s.excluded_streaks and a.bets=o.bets),'label partitions')
from (select ticker(filename) as chain,rule,sum(streaks) streaks,sum(players) players,sum(bets) bets,
 coalesce(sum(streaks) filter(custodial or mixed),0) excluded
 from read_csv('results/*-labels.csv',filename=true) group by all) a
join original o using(chain,rule) join summaries s using(chain,rule) where s.variant='omit_either';

select checked(count(*)=6 and bool_and(shared_bets<=least(a.bets,b.bets)
 and identical_bets<=shared_bets and identical_streaks<=least(first_streaks_touching,second_streaks_touching)
 and first_streaks_touching<=a.streaks and second_streaks_touching<=b.streaks),'pairwise overlaps')
from read_csv('results/*-overlap.csv',filename=true)
join original a on ticker(filename)=a.chain and first_rule=a.rule
join original b on ticker(filename)=b.chain and second_rule=b.rule;

select checked(bool_and(covered and not missing_height and (direct or not payout_spent) and raises>=streaks),
 'prior settlement coverage') from 'results/*-witnesses.csv';

select checked(count(*)=2 and bool_and(f1=2*common/(old_pairs+new_pairs)),'historical wallet comparison')
from 'results/*-wallets.csv';

select checked(sum(bets)=(select streaks from original where chain='BCH' and rule=1)
 and cents(sum(net_usd))=(select cents(first_usd) from original where chain='BCH' and rule=1)
 and countif(evidence in ('no_outpoint','check_amount'))=0
 and sum(bets) filter(y)=(select retained from 'results/BCH-continuation.csv' where y=1)
 and sum(bets) filter(not y)=(select retained from 'results/BCH-continuation.csv' where y=0),
 'Flat opening prizes and gains') from 'results/BCH-flat-audit.csv';

select checked(cents(top1pct_opening_gain_usd+other_opening_net_usd)=cents(o.first_usd)
 and f.bets=o.streaks and f.players=o.players and
 (select sum(linked-retained) from 'results/BCH-continuation.csv')=o.missing_payments,
 'Flat opening concentration and exclusions')
from 'results/BCH-flat-concentration.csv' f cross join original o where o.chain='BCH' and o.rule=1;
