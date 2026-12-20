-- Reuse reachability and fixed positions on the unchanged barrier graph.
create temp view original as from 'baseline/invariant-streaks-20261216/reference/BCH/nodes.parquet';
create temp view nodes as from 'strategy/BCH-nodes.parquet';
select checked(countif(a.token is null or b.token is null or a.akey<>b.akey or a.h<>b.h or a.pos<>b.pos)=0,
'node correspondence') from original a full join nodes b using(actor,game,token);
copy (select s.*,a.fixed,0::bigint flags from nodes s join original a using(actor,game,token)
 order by actor,game,seq) to 'bounds/BCH/inputs.parquet' (compression zstd);
copy (select actor,game,token, row_number() over(partition by actor order by game,seq) node
 from nodes) to 'bounds/BCH/index.parquet' (compression zstd);
-- Join by unique transaction token in two steps to avoid an actor cross product.
create temp table tx as select actor,token,arank from 'strategy/BCH-player.parquet';
create temp table parents as select a.arank i,p.dst,p.actor from
 'baseline/invariant-streaks-20261216/reference/BCH/paths.parquet' p join tx a on p.src=a.token where a.actor=p.actor;
copy (select a.i::bigint i,b.arank::bigint j,a.actor::bigint actor from parents a join tx b on a.dst=b.token
 order by a.actor,a.i,b.arank) to 'bounds/BCH/edges.parquet' (compression zstd);
select checked(countif(i>=j)=0 and count(*)=(select count(*) from 'baseline/invariant-streaks-20261216/reference/BCH/paths.parquet'),'closure') from 'bounds/BCH/edges.parquet';
