-- Replay every possible adjacent join in the full original history. Steps that
-- C++ omitted are resets of length one. Every break, including a break between
-- two such singletons, must fail the next-stake test or hit a barrier.
create temp view population as
select actor,game,seq,token,b,n,d,y,
 case when reason is null or reason not in ('eligible','mixed_or_unknown_outcome')
       or coalesce(b,0)<=0 or coalesce(n,0)<=0 or coalesce(d,0)<=0 then 0
      when y in (0,1) and n>d then 3 else 1 end permit
from '@C@-input.parquet';
create temp view candidates as from '@C@-candidates.parquet';
select checked(count(*) filter(rule is null or rule not in (1,2,3) or whole_key is null
 or position is null or length is null or token is null)=0,'Missing candidate fields') from candidates;
create temp table adjacent as
select token,b,n,d,y,permit,
 lead(token) over w successor,lead(b) over w stake,lead(n) over w num,
 lead(d) over w den,lead(permit,1,0) over w next_permit
from population window w as(partition by actor,game order by seq);
select checked(count(*)=count(distinct token),'Repeated step in input') from adjacent;

-- A loss increases D'Alembert's level. Reflect the cumulative balance of
-- losses minus wins at zero to recover the level prescribed for the next step.
create temp table levels as
with changes as (
 select c.token,c.whole_key,c.position,
   sum(if(a.y=0,1,-1)) over(partition by c.whole_key order by c.position
       rows unbounded preceding)::int delta
 from candidates c join adjacent a using(token) where c.rule=3
)
select token,1+delta-least(0,min(delta) over(partition by whole_key
 order by position rows unbounded preceding)) next_level from changes;

-- With no candidate membership this step is its own opening bet. For a
-- singleton, a loss implies level two and a win leaves the level at one.
create macro fits(actual,prescribed) as
 (100*actual between 95*prescribed and 105*prescribed);
create macro replay(k) as table
with labels as (
 select token,whole_key,position,length from candidates where rule=k
), transitions as (
 select a.*,c.whole_key,c.position,c.length,
  z.whole_key next_key,z.position next_position,z.length next_length,
  coalesce(o.b,a.b)::hugeint base,coalesce(o.n,a.n) first_n,coalesce(o.d,a.d) first_d,
  coalesce(l.next_level,if(a.y=0,2,1)) as d_level
 from adjacent a left join labels c using(token)
 left join labels z on a.successor=z.token
 left join (select token,b,n,d from adjacent where k<>1) o on c.whole_key=o.token
 left join (select * from levels where k=3) l on a.token=l.token
), tested as (
 select *,
 case when permit<k or next_permit<k then false
      when k=1 then fits(stake::hugeint,b::hugeint)
      when k=2 and y=1 then fits(stake::hugeint,base)
      when k=2 then fits(stake::hugeint*d*(num-den),b::hugeint*n*den)
      when k=3 then fits(stake::hugeint*first_d*(num-den),d_level*base*(first_n-first_d)*den)
 end should_extend
 from transitions
)
select count(*) row_count,count(whole_key) members,countif(position>1) non_openers,
 countif(should_extend) links,
 countif(whole_key is not null and (permit<k or length<2 or position not between 1 and length
  or (position=1)<>(token=whole_key))) invalid,
 countif(should_extend is distinct from coalesce(position<length,false)) wrong_boundary,
 countif(should_extend and (next_key is distinct from whole_key
  or next_position is distinct from position+1 or next_length is distinct from length)) broken_link
from tested;

-- Each accepted link accounts for exactly one non-opening member. Counting
-- them independently catches orphaned suffixes, including a missing opener.
create macro verified(k) as table
select checked(row_count=(select count(*) from adjacent)
 and members=(select count(*) from candidates where rule=k)
 and links=non_openers and invalid+wrong_boundary+broken_link=0,
 'Candidate boundary or membership mismatch in rule '||k::varchar) as passed
from replay(k);
select * from verified(1);
select * from verified(2);
select * from verified(3);

-- The old profit program has a second slot for the historical partial
-- parallel sample. The complete comparison now has its own directory.
copy (from '@C@-members.parquet' where false) to '@C@-parallel-members.parquet';
