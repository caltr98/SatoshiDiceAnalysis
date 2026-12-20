create view events as select id,actor,g,h,pos,executed,b,y,net,price,
 m_num//nullif(gcd(m_num,m_den),0) as n,m_den//nullif(gcd(m_num,m_den),0) as d
 from '../ledger/@C@-events.parquet' where barrier;
select checked(count(*)=count(distinct id) and min(id)>0 and min(g)>0
 and countif(actor is null or g is null or (executed and (price is null or price<=0)))=0,'event keys or prices') from events;
create table transactions as
 select actor,h,pos,token as akey,(row_number() over(partition by actor order by h,seq))::int arank
 from '@C@-order.parquet';
create table tagged as select e.*, t.akey,t.arank from events e join transactions t using(actor,h,pos);
select checked(count(*)=(select count(*) from events),'missing transactions') from tagged;
drop table transactions;

-- Same step definition as invariant-streaks-20261216/grouped.sql, with
-- the prior actor ordering now projected onto each game address.
create macro reason(active,records,missing,stakes,odds,mixed_y) as case
 when active<>records then 'unresolved_execution'
 when missing then 'missing_stake_or_odds'
 when stakes then 'mixed_stakes'
 when odds then 'mixed_multipliers'
 when mixed_y then 'mixed_or_unknown_outcome'
 else 'eligible' end;
create macro groups_for(by_game) as table
 select actor,h,pos,akey,arank,if(by_game,g,0) as game,min(id) token,
 min(b) b,min(n) n,min(d) d,if(count(y)=count(*) and min(y)=max(y),min(y),-1) y,
 reason(countif(executed),count(*),
 countif(b is null or b<=0 or n is null or d is null or n<=0 or d<=0)>0,
 min(b)<>max(b),min(n)<>max(n) or min(d)<>max(d),
 not any_value(by_game) and (count(y)<count(*) or min(y)<>max(y))) as reason,
 countif(executed)::int outputs,sum(b) filter(executed)::bigint cash,
 sum(net) filter(executed)::bigint gain,
 countif(executed and (net is null or b is null))::int gaps,
 sum(b::hugeint*price) filter(executed and net is not null) usd_stake,
 sum(net::hugeint*price) filter(executed) usd_net,
 min(g) filter(executed)<>max(g) filter(executed) as multi_game,
 min(g)<>max(g) as possible_multi
 from tagged group by 1,2,3,4,5,6;
create table player_steps as select *,arank seq from groups_for(false);
select checked(countif(akey<>token)=0 and count(distinct token)=count(*),'ambiguous player tokens') from player_steps;
copy player_steps to '@C@-player.parquet' (compression zstd);
copy (select id,akey,min(id) over(partition by akey,g) fkey from tagged)
 to '@C@-tokens.parquet' (compression zstd);
drop table player_steps;
create table addresses as select * exclude(multi_game,possible_multi) from groups_for(true);
drop table tagged;
copy (select a.*,p.multi_game,p.possible_multi,
 (row_number() over(partition by a.actor,a.game order by a.arank))::int seq
 from addresses a join '@C@-player.parquet' p using(akey))
 to '@C@-address.parquet' (compression zstd);
drop table addresses;
copy (from '@C@-player.parquet' union all from '@C@-address.parquet') to '@C@-nodes.parquet' (compression zstd);
create view inputs as from '@C@-nodes.parquet';
select checked(count(*)=count(distinct (game=0,token)) and
 countif(reason='eligible' and (outputs<1 or cash is null or cash<>b*outputs or cash<=0))=0 and
 sum(outputs)=2*(select countif(executed) from events),'bad step cash or join') from inputs;
copy (select game=0 as player,reason,count(*) as steps,sum(outputs) as bets,sum(gaps) as missing,
 countif(multi_game) as simultaneous from inputs group by all order by all)
 to '@C@-eligibility.csv' (header);
