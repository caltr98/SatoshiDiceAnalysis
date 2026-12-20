-- Reuse the historical observed-input WalletExplorer population, not inferred funding sources.
create temp table wallet_pairs as
select o.old_wallet_id,coalesce(c.updated_cluster_id,o.current_cluster_id) actor,sum(o.observed_address_count)::bigint n
from '../../../input/old_overlap.parquet' o left join '../../../output/changes.parquet' c on o.current_cluster_id=c.july_cluster_id
group by 1,2;
create temp table wallet_stats as
select count(*) wallets,countif(k>1) split_wallets,sum(n) as pairs,sum(n*(n-1)) as old_pairs from
 (select old_wallet_id,count(*) k,sum(n) n from wallet_pairs group by 1);
create temp table actor_stats as
select actor,count(*) wallets,sum(n) n from wallet_pairs group by actor;
create temp table agreement as
select *,2*common/(old_pairs+new_pairs) f1 from wallet_stats
cross join (select sum(n*(n-1)) new_pairs,countif(wallets>1) merged_actors from actor_stats)
cross join (select sum(n*(n-1)) common from wallet_pairs);
select checked(count(*)=1 and bool_and(a.pairs=b.pairs and a.split_wallets=b.split_wallets and a.f1=b.f1),'WalletExplorer scope')
from agreement a cross join '../../../output/wallet_agreement.csv' b;
copy agreement to 'results/@C@-wallets.csv' (header);
create temp table actors as
select a.actor,coalesce(w.wallets,0) wallets,coalesce(m.service_name is not null
 and not(m.banned or m.conflicted) and (list_contains(m.tags,'exchange') or list_contains(m.tags,'wallet_service')),false) custodial
from (select distinct actor from kept) a left join actor_stats w using(actor)
left join '../../sd-history-rebuild-980113-payment-combined/figure4/meta.parquet' m using(actor);
select checked(count(*)=count(distinct actor),'actor duplicate') from actors;
copy (select rule,actor,custodial,wallets>1 as mixed,wallets>0 as mapped,
 row_number() over(partition by rule order by turnover desc,actor) as rank_n,
 count(*) over(partition by rule) as actors,turnover
 from (select rule,actor,sum(priced_stake) as turnover from kept group by all)
 join actors using(actor)) to 'scratch/@C@-identity.parquet' (compression zstd);
