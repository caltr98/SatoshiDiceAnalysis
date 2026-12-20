-- Fig. 5 uses streaks for the first three rows and actor totals for row four.
create temp view selected as from '@C@-kept.parquet';
create temp view values_used as
select rule,'n' field,n::double x from selected union all
select rule,'heights',span+1 from selected union all
select rule,'net_usd',net_usd from selected union all
select rule,'identity',sum(priced_net)/1e20 from selected group by actor,rule;
create temp table frequencies as select rule,field,x,count(*) n from values_used group by all;
copy (from frequencies order by rule,field,x) to 'figures/@C@-distribution.parquet' (compression zstd);
create temp table population as select rule,field,sum(n) observations,min(x) low,max(x) high
 from frequencies group by all;
select checked(count(*)=12 and countif(observations<>if(field='identity',players,streaks))=0,
 'Fig. 5 denominators') from population join '@C@-streaks.csv' using(rule);
copy (from population order by rule,field) to 'figures/@C@-counts.csv' (header);
copy (select rule,streaks,players from '@C@-streaks.csv' order by rule) to 'figures/@C@-streaks.csv' (header);
-- Fig. 6 endpoint counts and counts at the labelled bankroll ticks.
create temp view hits as from '@C@-hits.parquet' where not side;
create temp table reference_counts as
select rule,k,count(*) reached,countif(required<=opening) at1,countif(required<=10*opening) at10,
 countif(required<=100*opening) at100,countif(required<=1000*opening) at1000
from hits group by all;
create temp table plotted as
select list_position(['Flat','M','D'],strategy) as rule,k,max(lower_n) reached,
 coalesce(max(lower_n) filter(num<=den),0) at1,coalesce(max(lower_n) filter(num<=10*den),0) at10,
 coalesce(max(lower_n) filter(num<=100*den),0) at100,coalesce(max(lower_n) filter(num<=1000*den),0) at1000
 from '@C@-curves.parquet' group by all;
select checked(count(*)=102,'Fig. 6 plotted endpoints and ticks') from
 reference_counts join plotted using(rule,k,reached,at1,at10,at100,at1000);
copy (from reference_counts order by rule,k) to 'figures/@C@-endpoints.csv' (header);
