create temp table edges as
select x.actor,p.h,p.src,p.dst
from closure p join nodes x on p.h=x.h and p.src=x.pos
join nodes y on p.h=y.h and p.dst=y.pos and x.actor=y.actor;
create temp table changed as select distinct actor,h from edges where src>dst;
-- Physical order is already the minimum eligible order in all other blocks.
copy (select n.actor,n.h,n.pos,coalesce(e.dst,-1)
 from nodes n join changed using(actor,h) left join edges e
 on n.actor=e.actor and n.h=e.h and n.pos=e.src order by 1,2,3,4)
 to 'strategy/BCH-edges.txt' (header false, delimiter ' ');
