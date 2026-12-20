-- Match step tokens to original betting outputs. The two scopes share IDs
-- only where the address contains the lowest transaction event ID.
create temp table raw as
select r.side,r.rule,r.whole_key,r.idx as position,r.length,r.token,s.akey,s.actor,s.game,s.arank,s.seq,
 s.h,s.pos,s.b,s.y,s.cash,s.gain,s.gaps as missing,s.outputs,s.usd_stake,s.usd_net,s.multi_game,s.possible_multi
from '@C@-raw.parquet' r join '@C@-nodes.parquet' s
on r.token=s.token and (r.side or r.rule=1)=(s.game<>0)
where s.reason='eligible';
select checked(count(*)=(select count(*) from '@C@-raw.parquet') and countif((rule<>1 and y<0)
 or outputs<=0 or cash<>b*outputs)=0 and count(distinct(side,rule,token))=count(*),'raw member eligibility')
from raw;
create temp table groups_seen as select side,rule,whole_key,actor,game,
 count(*) n,sum(outputs) wagers,sum(missing) gaps,bool_or(multi_game) simultaneous,
 bool_or(possible_multi) possible,min(seq) lo,max(seq) hi
 from raw group by all;
select checked(count(*)=count(distinct(side,rule,whole_key)) and countif(n<2 or n<>hi-lo+1)=0,'group boundaries') from groups_seen;
-- Steps must match at every transaction and include all of its executed
-- outputs to duplicate a player-wide streak. Equal outpoint sets are exact.
create temp table duplicates as
select a.rule,a.whole_key
from raw a join raw b on a.rule=b.rule and a.akey=b.akey and a.outputs=b.outputs
where a.side and not b.side and a.length=b.length
group by a.rule,a.whole_key,b.whole_key,a.length having count(*)=a.length;
create temp table selected as
select s.*,s.side and d.whole_key is not null as duplicate
from groups_seen s left join duplicates d on s.rule=d.rule and s.whole_key=d.whole_key;
copy (select rule,simultaneous,possible,duplicate,count(*) streaks,
 sum(wagers) bets,countif(gaps>0) missing from selected where side group by all order by all)
 to '@C@-parallel-audit.csv' (header);
create view members as
select r.*,s.gaps from raw r join selected s using(side,rule,whole_key)
where not r.side or (s.simultaneous and not s.duplicate);
select checked(countif(position<>seq-lo+1 or length<>n or (position=1 and token<>whole_key))=0,'step sequence') from members join selected using(side,rule,whole_key);
copy (select * exclude(side) from members where not side) to '@C@-members.parquet' (compression zstd);
copy (select * exclude(side) from members where side) to '@C@-parallel-members.parquet' (compression zstd);
