-- Each member is a single output. Independently validate the position,
-- next-stake band, history, coverage and one-use constraint before selection.
create temp table members as select r.*,e.* exclude(id)
from read_csv('@P@.csv',header=true,columns={'rule':'INTEGER','whole_key':'INTEGER','position':'INTEGER','id':'INTEGER'}) r
join '@P@.parquet' e using(id);
select checked(count(*)=count(distinct(rule,id)) and count(*)=(select count(*) from '@P@.csv')
 and countif(rule not in (1,2,3) or (rule>1 and (y<0 or n<=d)) or (position=1)<>(id=whole_key))=0,
 'membership, opening or rule eligibility') from members;
create temp table groups_seen as select rule,whole_key,min(actor) actor,min(seq) lo,
 count(*) as steps,countif(net is null) gaps from members group by rule,whole_key;
select checked(countif(m.actor<>s.actor or m.seq-s.lo+1<>m.position or s.steps<2 or m.position>s.steps)=0
 and count(*)=count(distinct(m.rule,m.whole_key,m.position)), 'position or actor') from members m join groups_seen s using(rule,whole_key);
create temp table bands as
with ordered as (
 select rule,whole_key,position,b,n,d,g,lag(b) over w pb,lag(g) over w pg,lag(y) over w py,
 lag(n) over w pn,lag(d) over w pd,first_value(b) over w fb,first_value(n) over w fn,first_value(d) over w fd,
 coalesce(sum(if(y=0,1,-1)) over(partition by rule,whole_key order by position
 rows between unbounded preceding and 1 preceding),0) as delta
 from members window w as(partition by rule,whole_key order by position)
), levels as (
 select *,1+delta-min(delta) over(partition by rule,whole_key order by position) as lev from ordered
), products as (
 select *,case when rule=1 then pb::hugeint when rule=2 and py=0 then pb::hugeint*pn*d
 when rule=2 then fb else lev*fb*(fn-fd)*d end as goal,
 b::hugeint*case when rule=2 and py=0 then pd::hugeint*(n-d)
 when rule=3 then fd::hugeint*(n-d) else 1 end as actual
 from levels where position>1
)
select rule,count(*) as links,countif(g=pg) same_address,
 countif(goal is null or actual is null or actual*100 not between goal*95 and goal*105) outside_band
 from products group by rule;
select checked(count(*)=3 and sum(outside_band)=0 and countif(tied_after_cost>multiple_maximum
 or multiple_maximum>linked_pairs or multiple_maximum>multibet_pairs or linked_pairs>pairs)=0,'links and tolerance')
from bands join 'results/@S@-@C@-matches.csv' using(rule,links,same_address);
copy (select m.*,s.gaps from members m join groups_seen s using(rule,whole_key)) to '@P@-members.parquet' (compression zstd);
drop table members;
create temp table keys2 as select whole_key,position,h,pos,b,y,n,d from '@P@-members.parquet' where rule=2 and gaps=0;
copy (select whole_key,position,h,b,y,n,d from keys2 order by whole_key,position) to '@P@-2.steps' (delimiter ' ',header false);
create temp table outgoing2 as select a.whole_key,a.position,p.h,p.dst
 from 'prior/previous/order/@C@-pairs.parquet' p join keys2 a on a.h=p.h and a.pos=p.src;
copy (select a.whole_key,a.position,b.position from outgoing2 a join keys2 b
 on a.whole_key=b.whole_key and a.h=b.h and a.dst=b.pos order by all)
 to '@P@-2.edges' (delimiter ' ',header false);
drop table outgoing2;
drop table keys2;
create temp table keys3 as select whole_key,position,h,pos,b,y,n,d from '@P@-members.parquet' where rule=3 and gaps=0;
copy (select whole_key,position,h,b,y,n,d from keys3 order by whole_key,position) to '@P@-3.steps' (delimiter ' ',header false);
create temp table outgoing3 as select a.whole_key,a.position,p.h,p.dst
 from 'prior/previous/order/@C@-pairs.parquet' p join keys3 a on a.h=p.h and a.pos=p.src;
copy (select a.whole_key,a.position,b.position from outgoing3 a join keys3 b
 on a.whole_key=b.whole_key and a.h=b.h and a.dst=b.pos order by all)
 to '@P@-3.edges' (delimiter ' ',header false);
drop table outgoing3;
drop table keys3;
