-- One input row per linked output. The original matching run checks each
-- reversal of a raise classification on the same set of matched bets.
create temp table members as
select m.rule,m.whole_key,m.position,m.id as token,m.actor,0 as game,
 m.seq as arank,m.seq,m.h,m.pos,m.b,m.y,m.b as cash,m.net as gain,1 as outputs,m.gaps,
 0 as usd_stake,0 as usd_net
from '../matching/reference/@C@-members.parquet' m
left join '../matching/reference/@C@-decisions.parquet' d using(rule,whole_key)
where d.decision='Keep' or m.rule=1;
select checked(count(*)=count(distinct(rule,token)) and
 countif(rule<>1 and (gaps<>0 or y<0))=0,'unique retained members') from members;
copy members to '@C@-members.parquet' (compression zstd);
copy (from members where false) to '@C@-parallel-members.parquet';
copy (select distinct token as id,token as akey,token as fkey from members) to '@C@-tokens.parquet';
copy (with rates as (
 select rule,whole_key,count(distinct(n,d))>1 changed
 from '../matching/reference/@C@-members.parquet' m
 semi join (select rule,token as id from members where gaps=0) using(rule,id) group by all
)
select rule,count(*) as streaks,countif(changed) as switched from rates group by rule order by rule)
 to '@C@-switches.csv' (header);
