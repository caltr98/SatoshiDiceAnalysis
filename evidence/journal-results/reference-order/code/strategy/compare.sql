-- Apply to an all-orders run on exactly the same ledger. BTC is unchanged.
create temp view fixed as from '../baseline/trajectory-bounds-20261216/@C@/fixed.parquet' where cert&1=1 and gaps=0;
create temp table old_members as
with reps as (select actor,rule,whole_key,min(rid) rid from '../baseline/trajectory-bounds-20261216/@C@/paths.parquet'
 where whole_key>0 group by all)
select r.actor,r.rule,r.whole_key old_root,l.token
from reps r join fixed f using(actor,rule,whole_key)
join '../baseline/trajectory-bounds-20261216/@C@/links.parquet' l using(actor,rule,rid);
create temp table matched as
select actor,rule,old_root,whole_key,count(*) steps
from old_members join '@C@-members.parquet' using(actor,rule,token)
where gaps=0 group by all;
create temp table compare as
select f.rule,f.actor,f.whole_key old_root,m.whole_key,m.steps,f.n old_size,k.n,
 f.wagers old_wagers,k.wagers,f.stake old_stake,k.stake,f.net old_net,k.net,f.capital_min,f.capital_max,k.capital,
 f.relaxed=0 and f.capital_min<f.capital_max or f.min_c<f.max_c as changes_cost,
 f.sure,f.early,f.late,k.first_hit,f.start_min<>f.start_max as uncertain_first, k.raised,
 f.always&8=8 as must_raise, f.ever&8=8 as may_raise
from fixed f left join matched m on m.actor=f.actor and m.rule=f.rule and m.old_root=f.whole_key
left join '@C@-kept.parquet' k on k.rule=m.rule and k.actor=m.actor and k.whole_key=m.whole_key;
select checked(count(*)=(select count(*) from fixed) and count(distinct(rule,whole_key))=count(*)
 and countif(whole_key is null or n is null or old_size<>steps or n<>steps or wagers<>old_wagers
 or net<>old_net or stake<>old_stake or capital<capital_min or capital>capital_max)=0,'invariant BTC stake, net, membership, capital') from compare;
select checked(countif((sure=1 and first_hit is null) or (early is null and first_hit is not null)
 or first_hit<early or first_hit>late)=0,'first hit outside bounds') from compare;
copy compare to '@C@-invariant.parquet' (compression zstd);
copy (select rule,count(*) as invariant,countif(capital_min=capital_max) as old_retained,
 countif(changes_cost) as changes_cost,countif(capital_min<>capital_max and not changes_cost) as inconclusive,
 countif(capital_min=capital_max and uncertain_first) as former_uncertain_start,
 countif(capital_min=capital_max and early is not null and (sure=0 or early<n and late=n)) as former_uncertain_ending,
 countif(capital_min=capital_max and sure=1) old_must_profit,
 countif(capital_min=capital_max and first_hit is not null) reference_profit_on_retained,
 countif(capital_min=capital_max and first_hit=n) reference_stop_on_retained
 from compare group by all order by all) to '@C@-invariant.csv' (header);
