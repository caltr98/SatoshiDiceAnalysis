-- Section 4.1 counts every executed bet of a player in a block with multiple
-- admissible orders. A transaction with several bets is still only one node.
create temp view wagers as
select actor,h,pos,id,bet_vout from '../ledger/BTC-events.parquet' where executed;
create temp view paths as from '../candidate/previous/order/BTC-pairs.parquet';
select checked(count(*)=count(distinct id) and count(*)=count(distinct(h,pos,bet_vout))
 and count(*)=count(actor),'BTC outpoint coverage') from wagers;
select checked(count(*)=count(distinct(h,src,dst)) and countif(src>=dst)=0,'BTC closure') from paths;
create temp table tx as select actor,h,pos,count(*) bets from wagers group by all;
select checked(count(*)=count(distinct(h,pos)),'transaction attribution') from tx;
create temp table ranks as
select *,lag(pos) over(partition by actor,h order by pos) prior_pos from tx;
create temp table groups_seen as
select r.actor,r.h,count(*) n,sum(r.bets) bets,
 countif(r.prior_pos is not null and p.src is null)>0 ambiguous
from ranks r left join paths p on r.h=p.h and r.prior_pos=p.src and r.pos=p.dst
group by r.actor,r.h;
-- Independent test. A unique order requires every pair to be comparable.
create temp table linked as
select a.actor,a.h,count(*) k
from paths p join tx a on p.h=a.h and p.src=a.pos
join tx z on p.h=z.h and p.dst=z.pos and z.actor=a.actor group by a.actor,a.h;
select checked(sum(bets)=(select count(*) from wagers)
 and countif(ambiguous<>(coalesce(k,0)<n*(n-1)//2) or k>n*(n-1)//2)=0,
 'adjacent and all-pair counts disagree') from groups_seen left join linked using(actor,h);
copy (select sum(bets) total,sum(bets) filter(where ambiguous) as ambiguous,
 countif(ambiguous) affected_player_blocks from groups_seen)
 to 'BTC-ambiguity.csv' (header);
