create temp table reconciled as select k.*,t.test,t.reference_raise,if(t.test>=4,'Unresolved',if(k.raised,'Yes','No')) as label
from (from 'strategy/BCH-kept.parquet' where rule=2) k full join 'raises/BCH.csv' t using(whole_key);
select checked(count(*)=count(distinct whole_key) and countif(test is null or raised is null or raised<>reference_raise)=0,'raise alignment') from reconciled;
copy (select label,count(*) streaks,countif(net>0) as ahead,sum(stake) wagered_sats, sum(net) net_sats,
sum(priced_stake)/1e20 as wagered, sum(priced_net)/1e20 as player_net,100.*sum(priced_net)/sum(priced_stake) as roi
from reconciled group by all order by label) to 'qa/BCH-raises.csv' (header);
copy (select test,raised,count(*) as streaks,min(n) min_steps,max(n) max_steps from reconciled group by all order by test,raised) to 'qa/BCH-certainty.csv' (header);
copy (select whole_key,label,test,actor from reconciled) to 'raises/BCH-labels.parquet' (compression zstd);
