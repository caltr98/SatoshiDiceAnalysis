create temp table fixed as
with indices as (select *,game=0 player from 'bounds/BCH/index.parquet')
select s.*,i.token ref_key from 'bounds/BCH/stable.csv' s join indices i on i.actor=s.actor and s.whole_key=i.node and (s.rule<>1)=i.player;
select checked(count(*)=(select count(*) from 'bounds/BCH/stable.csv') and
count(*)=(select count(distinct (actor,rule,root)) from 'bounds/BCH/steps.csv' s join 'bounds/BCH/index.parquet' i on i.token=s.token and (i.game=0)=(s.rule<>1) where whole=1),'invariant keys') from fixed;
create temp table pathcheck as
select f.*,k.n,k.capital,k.first_hit,k.net,k.stake as amount, c.certain,c.early,c.late
from fixed f left join 'strategy/BCH-kept.parquet' k on k.whole_key=f.ref_key and k.rule=f.rule and k.actor=f.actor
left join (from 'bounds/BCH/ranges.csv' where lo=0) c on c.actor=f.actor and c.rule=f.rule and c.whole_key=f.whole_key
where f.gaps=0;
select checked(countif(capital is null or net<>recorded or stake<>amount or capital not between capital_min and capital_max
 or (certain=1 and first_hit is null) or (early is null and first_hit is not null) or first_hit<early or first_hit>late)=0,'reference differs from invariant sets') from pathcheck;
copy pathcheck to 'bounds/BCH/checked.parquet' (compression zstd);
copy (select rule,count(*) as invariant,countif(capital_min=capital_max) as old_retained,
 countif(capital_min<>capital_max and relaxed=0) changes_cost, countif(capital_min<>capital_max and relaxed<>0) inconclusive,
 countif(capital_min=capital_max and start_min<>start_max) former_uncertain_start,
 countif(capital_min=capital_max and early is not null and (certain=0 or early<n and late=n)) former_uncertain_ending,
 countif(capital_min=capital_max and certain=1) old_must_profit,countif(capital_min=capital_max and first_hit is not null) reference_profit_on_retained,
 countif(capital_min=capital_max and first_hit=n) reference_stop_on_retained
 from pathcheck group by rule order by rule) to 'qa/BCH-invariant.csv' (header);
