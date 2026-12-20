-- Reconstruct each retained sequence from individual executed outputs.
-- The primary and alternative orderings use player tokens, the address check
-- uses per-address tokens. No cash, profit or peak field is read from the scanner.
create temp view selected as
select actor,rule,whole_key,position,token,game,outputs from '@C@-members.parquet' where gaps=0;
create temp table ids as
select s.*,t.id from selected s join '../candidate/strategy/@C@-tokens.parquet' t
 on t.akey=s.token where s.game=0
union all
select s.*,t.id from selected s join '../candidate/strategy/@C@-tokens.parquet' t
 on t.fkey=s.token where s.game<>0;
select checked(count(*)=(select sum(outputs) from selected)
 and count(*)=count(distinct(rule,id)),'overlapping or absent bets') from ids;
create temp table moves as
select i.actor,i.rule,i.whole_key,i.position,count(*) bets,sum(e.b) stake,sum(e.net) gain,
 sum(e.b::hugeint*e.price) volume,sum(e.net::hugeint*e.price) profit,
 countif(i.actor<>e.actor or (i.game<>0 and i.game<>e.g) or e.b is null or e.net is null or e.price is null) bad
from ids i join '../ledger/@C@-events.parquet' e using(id)
where e.executed group by all;
select checked(sum(bad)=0 and count(*)=(select count(*) from selected),'incomplete step replay') from moves;
create temp table runs as
with paths as (
 select *,sum(gain) over(partition by rule,whole_key order by position) balance
 from moves
)
select rule,actor,whole_key,sum(bets) bets,sum(volume) volume,sum(profit) profit,
 sum(gain)>0 ahead,max(balance)>=max(stake) filter(position=1) reached
from paths group by all;
create temp view audit as
select rule,count(*) streaks,count(distinct actor) players,sum(bets) bets,
 sum(volume)/1e20 wagered,sum(profit)/1e20 result,countif(ahead) ahead,countif(reached) reached
from runs group by rule;
select checked(count(*)=3 and countif(round(c.wagered-v.wagered,2)<>0 or round(c.result-v.result,2)<>0)=0,
 'sensitivity replay differs from selected populations')
from audit v join '@C@-comparison.csv' c using(rule,streaks,players,bets,ahead,reached);
