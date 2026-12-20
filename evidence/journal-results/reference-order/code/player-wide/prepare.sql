-- One scope and one order per run. No bet is pooled across scenarios.
create temp view population as from '@C@-input.parquet';
create temp table members as
select r.rule,r.whole_key,r.idx as position,r.length,r.token,s.akey,s.actor,s.game,s.arank,s.seq,
 s.h,s.pos,s.b,s.y,s.cash,s.gain,s.gaps as missing,s.outputs,s.usd_stake,s.usd_net,s.multi_game,s.possible_multi,
 s.n,s.d
from '@C@-raw.parquet' r join population s on r.token=s.token
where s.reason='eligible' or (r.rule=1 and s.reason='mixed_or_unknown_outcome');
select checked(count(*)=(select count(*) from '@C@-raw.parquet') and countif((rule<>1 and y<0)
 or outputs<=0 or cash<>b*outputs or length<2)=0 and count(distinct(rule,token))=count(*),'raw member eligibility')
from members;
create temp table groups_seen as select rule,whole_key,actor,game,
 count(*) n,sum(outputs) wagers,sum(missing) gaps,min(seq) lo,max(seq) hi
 from members group by all;
select checked(count(*)=count(distinct(rule,whole_key)) and countif(n<2 or n<>hi-lo+1)=0,'group boundaries') from groups_seen;
select checked(countif(position<>seq-lo+1 or length<>g.n or (position=1 and token<>whole_key))=0,'step sequence')
from members m join groups_seen g using(rule,whole_key,actor,game);
copy (select m.* exclude(n,d),g.gaps from members m join groups_seen g using(rule,whole_key,actor,game))
 to '@C@-candidates.parquet' (compression zstd);
create temp table progression2 as
select m.whole_key,m.position,m.token,m.h,m.pos,m.b,m.y,m.n,m.d
from members m join groups_seen g using(rule,whole_key,actor,game)
where m.rule=2 and g.gaps=0;
select checked(count(*)=count(distinct token) and countif(y not in (0,1) or n<=d or b<=0)=0,'rule 2 membership and rates') from progression2;
copy (select whole_key,position,h,b,y,n,d from progression2 order by whole_key,position)
to '@C@-2.steps' (delimiter ' ',header false);
-- Join source and destination by physical position, including paths via non-betting transactions.
create temp table outgoing2 as
select a.whole_key,a.position,p.h,p.dst from '../candidate/previous/order/@C@-pairs.parquet' p
join progression2 a on a.h=p.h and a.pos=p.src;
create temp table dependencies2 as
select a.whole_key,a.position as i,b.position as j
from outgoing2 a join progression2 b on a.whole_key=b.whole_key and a.h=b.h and a.dst=b.pos;
select checked(countif(i>=j)=0,'precedence failure') from dependencies2;
copy (from dependencies2 order by all) to '@C@-2.edges' (delimiter ' ',header false);
create temp table progression3 as
select m.whole_key,m.position,m.token,m.h,m.pos,m.b,m.y,m.n,m.d
from members m join groups_seen g using(rule,whole_key,actor,game)
where m.rule=3 and g.gaps=0;
select checked(count(*)=count(distinct token) and countif(y not in (0,1) or n<=d or b<=0)=0,'rule 3 membership and rates') from progression3;
copy (select whole_key,position,h,b,y,n,d from progression3 order by whole_key,position)
to '@C@-3.steps' (delimiter ' ',header false);
-- Join source and destination by physical position, including paths via non-betting transactions.
create temp table outgoing3 as
select a.whole_key,a.position,p.h,p.dst from '../candidate/previous/order/@C@-pairs.parquet' p
join progression3 a on a.h=p.h and a.pos=p.src;
create temp table dependencies3 as
select a.whole_key,a.position as i,b.position as j
from outgoing3 a join progression3 b on a.whole_key=b.whole_key and a.h=b.h and a.dst=b.pos;
select checked(countif(i>=j)=0,'precedence failure') from dependencies3;
copy (from dependencies3 order by all) to '@C@-3.edges' (delimiter ' ',header false);
