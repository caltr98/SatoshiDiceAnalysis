create temp view BTC_invariant as select actor,rule,whole_key from 'strategy/BTC-invariant.parquet' where capital_min=capital_max;
copy (select rule,count(*) as streaks,sum(priced_stake)/1e20 as turnover,sum(priced_net)/1e20 as gain,sum(first_net)/1e20 first_gain,sum(later_net)/1e20 later_gain
from 'strategy/BTC-kept.parquet' join BTC_invariant using(actor,rule,whole_key) group by all order by rule) to 'qa/BTC-invariant-gain.csv' (header);
create temp view BTC_pairs as select whole_key,position,h,lag(h) over(partition by whole_key order by position) as prior from 'strategy/BTC-members.parquet' where rule=2 and gaps=0;
select checked(countif(h<prior)=0 and countif(position=1 and prior is not null)=0, 'height reversal') from BTC_pairs;
select checked(count(*)=count(distinct whole_key) and count(*)=(select sum(streaks) from 'qa/BTC-raises.csv'),'reconciled labels')
from 'raises/BTC-labels.parquet';
create temp view BCH_invariant as select actor,rule,ref_key as whole_key from 'bounds/BCH/checked.parquet' where capital_min=capital_max;
copy (select rule,count(*) as streaks,sum(priced_stake)/1e20 as turnover,sum(priced_net)/1e20 as gain,sum(first_net)/1e20 first_gain,sum(later_net)/1e20 later_gain
from 'strategy/BCH-kept.parquet' join BCH_invariant using(actor,rule,whole_key) group by all order by rule) to 'qa/BCH-invariant-gain.csv' (header);
create temp view BCH_pairs as select whole_key,position,h,lag(h) over(partition by whole_key order by position) as prior from 'strategy/BCH-members.parquet' where rule=2 and gaps=0;
select checked(countif(h<prior)=0 and countif(position=1 and prior is not null)=0, 'height reversal') from BCH_pairs;
select checked(count(*)=count(distinct whole_key) and count(*)=(select sum(streaks) from 'qa/BCH-raises.csv'),'reconciled labels')
from 'raises/BCH-labels.parquet';
