-- The primary and alternate payment ledgers should have identical detector
-- inputs except at steps excluded under both interpretations.
create view original as select id,h,pos,actor,g,barrier,executed,y,b,m_num,m_den,price,net from '../ledger/BCH-events.parquet';
create view alternative as select id,h,pos,actor,g,barrier,executed,y,b,m_num,m_den,price,net from '../ledger/BCH-unresolved-events.parquet';
create temp table changed as
select o.id,o.actor,o.g,o.h,o.pos,o.barrier,o.executed,o.y,o.b,a.executed alt_executed,
 (o.id is null or a.id is null or (o.h,o.pos,o.actor,o.g,o.barrier) is distinct from (a.h,a.pos,a.actor,a.g,a.barrier)) structural
 from original o full join alternative a using(id)
 where o.id is null or a.id is null or (o.h,o.pos,o.actor,o.g,o.barrier,o.executed,o.y,o.b,o.m_num,o.m_den,o.price,o.net)
 is distinct from (a.h,a.pos,a.actor,a.g,a.barrier,a.executed,a.y,a.b,a.m_num,a.m_den,a.price,a.net);
select checked(count(*)=10 and countif(structural or not barrier or not executed or alt_executed or y<>1 or b is not null)=0,'variant differences') from changed;
create temp table affected as select distinct actor,h,pos from changed;
create temp table tagged as select id,actor,g,h,pos,executed,b,y,net,price,
 m_num//nullif(gcd(m_num,m_den),0) as n,m_den//nullif(gcd(m_num,m_den),0) as d,token akey,seq arank
 from alternative join affected using(actor,h,pos) join 'BCH-order.parquet' using(actor,h,pos) where barrier;
-- Reuse groups_for from nodes.sql.
create temp table player_alt as from groups_for(false);
create temp table address_alt as select g.* exclude(multi_game,possible_multi),p.multi_game,p.possible_multi
 from groups_for(true) g join player_alt p using(akey);
create temp table comparisons as
with primary_nodes as (select n.* from 'BCH-nodes.parquet' n join affected using(actor,h,pos)),
alternate_nodes as (from player_alt union all from address_alt)
select p.game,p.token,p.reason,p.multi_game,a.reason other,a.multi_game other_multi,
 p.token is null or a.token is null or p.game is distinct from a.game as structural,
 p.reason='eligible' or a.reason='eligible' as potentially_active,
 (p.reason='eligible') is distinct from (a.reason='eligible')
 or ((p.reason='eligible' or a.reason='eligible') and
  (p.b,p.n,p.d,p.y,p.cash,p.gain,p.gaps,p.outputs) is distinct from (a.b,a.n,a.d,a.y,a.cash,a.gain,a.gaps,a.outputs)) as changed_input
 from primary_nodes p full join alternate_nodes a on p.game=a.game and p.token=a.token;

create temp view matches as
select m.rule,m.whole_key,m.position,m.gaps,m.multi_game,
 c.token is not null as relevant,
 if(c.token is null,m.multi_game,c.other_multi) as alternate_multiple
 from 'BCH-parallel-members.parquet' m left join comparisons c using(game,token);
create temp table impact as select rule,whole_key,any_value(gaps) gaps,countif(relevant) as exposed_steps,
 countif(multi_game is distinct from alternate_multiple) changed_steps,
 bool_or(alternate_multiple) as keep_alternative
 from matches group by all;
copy (select rule,count(*) as streaks,countif(changed_steps>0) as affected,
 countif(not keep_alternative) removed,sum(wagers) filter(not keep_alternative) bets_removed,
 sum(priced_net) filter(not keep_alternative)/1e20 as net_removed,
 sum(priced_stake) filter(not keep_alternative)/1e20 as turnover_removed
 from impact join 'BCH-parallel-kept.parquet' using(rule,whole_key) group by rule order by rule) to 'BCH-side-variants.csv' (header);
copy (select * from impact where not keep_alternative) to 'BCH-side-variants.parquet' (compression zstd);
select checked(countif(structural or changed_input)=0,'detector input differences') from comparisons;
select checked(countif(potentially_active and other_multi and not multi_game)=0,'new side streaks possible') from comparisons;
