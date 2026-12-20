create temp table extra as select distinct parent from 'new_funding.parquet'
 anti join '../previous/figure4/BCH_sources.parquet' using(parent);
create temp table origin as select tx parent,coin,ins from '../previous/figure4/ctarget*.parquet' t
 semi join extra on extra.parent=t.tx;
select count(*),count(distinct parent),sum(len(ins)),countif(coin) from origin;
select count(*) from extra anti join origin using(parent);
create temp table names as
select distinct addr from
 (select unnest(ins).node addr from origin where not coin
 union all select addr from 'new_out.parquet'
 union all select addr from 'evidence.parquet') z
 anti join '../previous/figure4/alternatives/BCH_nodes.parquet' using(addr) where addr is not null;
select count(*) from names;
create temp table historical as select raw_node addr,address_id from '../../../../../output/clustering/bch-address-aliases.parquet'
 semi join names on raw_node=addr;
create temp table legacy as select address_id,cluster_id july_cluster_id
 from '../../../../../output/clustering/address-clusters.parquet' semi join historical using(address_id);
create temp table nodes as select addr,min(updated_cluster_id) actor
 from historical join legacy using(address_id) join '../../../input/july-cluster-crosswalk.parquet' using(july_cluster_id)
 group by addr having count(distinct updated_cluster_id)=1;
select count(*) from names anti join nodes using(addr);
select count(*), count(distinct addr) from 'evidence.parquet' e join nodes n using(addr) where e.actor<>n.actor;
select count(*), count(distinct addr) from 'new_out.parquet' semi join names using(addr) anti join nodes using(addr);
copy nodes to 'new_nodes.parquet' (compression zstd);
copy (from names anti join nodes using(addr)) to 'unmapped.parquet' (compression zstd);
copy (select parent,coin,unnest(ins).node addr from origin where not coin union all
 select parent,coin,null from origin where coin) to 'new_parent.parquet' (compression zstd);
