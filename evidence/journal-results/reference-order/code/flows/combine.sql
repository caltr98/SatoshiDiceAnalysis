create view bounds as from 'revised/*_bounds.csv';
create view previous as from 'previous/*_bounds.csv';
select checked(count(*)=count(distinct("chain",side,category)) and count(*)=39,
 'unique categories') from bounds;
select checked(count(*)=0,'changed category labels') from bounds full join previous using("chain",side,category)
 where bounds.estimated_sats is null or previous.estimated_sats is null;
select checked(abs(sum(estimated_sats)-max(estimated_denominator_sats))<1 and abs(sum(pct)-100)<1e-8,
 'panel sums'),"chain",side,count(*),sum(estimated_sats) from bounds group by "chain",side;
copy (select "chain",side,category,estimated_sats sats from bounds order by side desc,"chain" desc,
 (category='Earlier SatoshiDice payouts') desc,category) to 'revised/wager-flows.csv' (header);
copy (from bounds order by side desc,"chain" desc,pct desc) to 'revised/bounds.csv' (header);
copy (from 'revised/*_panels.csv' order by side desc,"chain" desc,pct desc) to 'revised/panels.csv' (header);
copy (from 'revised/*_controls.csv' order by "chain" desc) to 'revised/controls.csv' (header);
select "chain",side,category,min_pct,pct,max_pct from bounds where category like '%SatoshiDice%'
 or category in ('Same cluster','Unidentified payout recipient');
from 'revised/controls.csv';
