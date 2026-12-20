create temp table tags as select rule=1 as flat,token,bit_or((lo | (whole<<5) | (hi<<6)) << if(rule=3,12,0)) as bits
 from 'bounds/BCH/steps.csv' group by all;
copy (select x.* replace (coalesce(t.bits,0) as flags) from 'bounds/BCH/inputs.parquet' x left join tags t on x.token=t.token and (game<>0)=flat
 order by actor,game,seq) to 'bounds/BCH/tagged.parquet' (compression zstd);
select checked(count(*)=(select count(*) from 'bounds/BCH/inputs.parquet'),'tagged steps') from 'bounds/BCH/tagged.parquet';
copy (select exact,orders=1 single_order,count(*) histories,sum(orders) replays from 'bounds/BCH/counts.csv' group by all)
to 'qa/BCH-enumeration.csv' (header);
