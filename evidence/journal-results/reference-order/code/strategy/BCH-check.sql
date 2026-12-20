create temp table ranks as from read_csv('strategy/BCH-ranks.txt',delim=' ',header=false,
 columns={'actor':'int','h':'int','pos':'int','seq':'int'});
create temp table ordered as select n.*,coalesce(r.seq,n.pos) seq
 from nodes n left join ranks r using(actor,h,pos);
select checked(count(*)=(select count(*) from nodes) and count(distinct(actor,h,seq))=count(*),'not a permutation') from ordered;
select checked(count(*)=(select count(*) from ranks),'partial ordering') from nodes join changed using(actor,h);
select checked(countif(x.seq>=y.seq)=0 and count(*)=(select count(*) from edges),'invalid ancestry')
 from edges e join ordered x on e.h=x.h and e.src=x.pos
 join ordered y on e.h=y.h and e.dst=y.pos;
-- A postponed transaction with a lower position had a predecessor still pending.
create temp table release as
 select r.*,coalesce(max(a.seq),0) last_dep
 from ranks r left join edges e on e.h=r.h and e.dst=r.pos
 left join ranks a on e.h=a.h and e.src=a.pos group by all;
select checked(count(*)=0,'missed earliest eligible action')
 from release r join ranks s using(actor,h)
 where s.seq>r.last_dep and s.seq<r.seq and s.pos>r.pos;
copy ordered to 'strategy/BCH-order.parquet' (compression zstd);
