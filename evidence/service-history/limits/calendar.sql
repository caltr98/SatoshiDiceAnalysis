-- Apply the author-selected permissive bound in the gap between adjacent cap observations.
-- A direct return identifies a candidate cap when it equals the prize on b plus d-b.
create macro ensure(v,m) as if(coalesce(v,false),true,error(m));
create temp table b as from read_csv('limits/BCH-menu.txt',delim=' ',auto_detect=false,header=false,
 columns={'lo':'INT','hi':'INT','g':'INT','num':'BIGINT','den':'BIGINT','minimum':'BIGINT','ceiling':'BIGINT','rate_exact':'INT'});
create temp table l as
 select a.bet_txid,a.bet_vout,a.h,a.g,e.d,e.b,e.p,e.f,e.executed,e.status,e.price,e.day,
 a.capped,a.rejected,a.recorded,a.sent_sats,a.played_sats,a.is_paid,a.exact_paid,
 coalesce(e.executed and e.d>e.b and e.money_status='capped_stake_refund'
 and e.p+e.f=e.d-e.b+floor(e.b*a.multiplier)::bigint,false) as returned_cap
 from 'limits/evidence.parquet' a join 'ledger/BCH-unresolved-events.parquet' e using(bet_txid,bet_vout);
create temp table implied as
 with points as (select g,b as cap,min(h) as first_h,max(h) as last_h,count(*) n
 from l where returned_cap and h<=568537 group by all)
 select c.*,max(z.b) filter(z.p>0) as payment_max,max(z.played_sats) filter(z.recorded) as operator_max,
 greatest(payment_max,operator_max)<=c.cap as compatible
 from points c join l z on z.g=c.g and z.h<=c.last_h group by c.g,c.cap,c.first_h,c.last_h,c.n;
copy (from implied order by g,first_h) to 'limits/early-caps.csv' (header);
create temp table applied as
 with cuts as (select lo hh from b union select 980114 union select last_h+1 from implied where compatible),
 spans as (select hh,lead(hh) over(order by hh)-1 as last_h from cuts)
 select s.hh as lo,s.last_h as hi,b.g,b.num,b.den,b.minimum,
 least(b.ceiling,min(x.cap)) as ceiling,b.rate_exact from spans s
 join b on s.hh between b.lo and b.hi left join implied x on x.compatible and b.g=x.g and s.hh<=x.last_h
 where s.last_h is not null group by s.hh,s.last_h,b.g,b.num,b.den,b.minimum,b.ceiling,b.rate_exact;
select ensure(count(*)=0,'menu gap') from (select lo,hi,count(*) games,count(distinct g) n,count(distinct minimum) floors,
 lag(hi) over(order by lo) prev_hi from applied group by lo,hi) where games<>11 or n<>11 or floors<>1 or coalesce(prev_hi,478558)+1<>lo;
copy (from applied order by lo,g) to 'limits/BCH-applied.txt' (header false,delimiter ' ');
create temp table audit as select l.*,m.minimum,m.ceiling from l join applied m on m.g=l.g and l.h between m.lo and m.hi;
select ensure(count(*)=4504944 and countif(recorded and played_sats not between minimum and ceiling)=0
 and countif(rejected and sent_sats>=minimum)=0 and countif(capped and played_sats<>ceiling)=0
 and countif(exact_paid and sent_sats not between minimum and ceiling)=0 and countif(p>0 and b not between minimum and ceiling)=0,
 'positive acceptance or cap conflict') from audit;
copy (select count(*) outputs,countif(recorded) as operator_n,countif(capped) as caps,countif(rejected) as rejections,
 countif(recorded and (played_sats<minimum or played_sats>ceiling)) as record_violations,
 countif(rejected and sent_sats>=minimum) as bad_rejections,countif(capped and played_sats<>ceiling) as bad_caps,
 countif(is_paid) as direct_paid,countif(exact_paid) as at_rate,countif(exact_paid and sent_sats not between minimum and ceiling) as exact_violations,
 countif(p>0) as with_return,countif(p>0 and b not between minimum and ceiling) as outside_paid,
 countif(returned_cap) as caps_from_returns,countif(returned_cap and b<>ceiling) as conflicting_implied_caps,
 countif(executed and b<minimum) as ledger_below,countif(executed and b>ceiling) as ledger_above,
 countif(executed and b not between minimum and ceiling and (p is distinct from 0 or recorded)) as outside_with_evidence
 from audit) to 'limits/final-audit.csv' (header);
copy (select distinct w.id,case when l.b<minimum then 'below' else 'above' end as category
 from 'ledger/BCH-unresolved-events.parquet' e join audit l using(bet_txid,bet_vout)
 join '../BCH.parquet' w on e.actor=w.actor and e.h=w.h and e.pos=w.pos
 where e.executed and e.barrier and w.ok and e.b not between minimum and ceiling)
 to 'limits/final-affected.parquet';
copy (with touched as (
 select s.opening,bool_or(category='below') as small,bool_or(category='above') as large
 from 'BCH-steps.parquet' s join 'limits/final-affected.parquet' x using(id) group by s.opening)
 select r as rule,t.state,count(*) as total,coalesce(countif(small),0) as includes_below,coalesce(countif(large),0) as includes_above,
 coalesce(countif(small or large),0) as affected from 'BCH-tracks.parquet' t left join touched using(opening)
 cross join range(4) k(r) where r=0 or t.flags&(1<<greatest(0,r::int-1))>0 group by all order by 1,2)
 to 'limits/ledger-coverage.csv' (header);
copy (select x.* exclude(minimum_usd,ceiling_usd),round(m.minimum::hugeint*m.price/1e20,2) as minimum_usd,
 round(m.ceiling::hugeint*m.price/1e20,2) as ceiling_usd from 'limits/events-usd.csv' x
 join audit m on x.bet_txid=m.bet_txid and x.bet_vout=m.bet_vout order by x.h,x.game_id) to 'limits/dated-usd.csv' (header);
copy (select h,g,day,round(d::hugeint*price/1e20,2) as sent_usd,round(b::hugeint*price/1e20,2) as wagered_usd,
 round(f::hugeint*price/1e20,2) as refund_usd,round(p::hugeint*price/1e20,2) as payment_usd,returned_cap
 from audit where (h,g) in (select (h,g) from audit where returned_cap and b<>ceiling) and p>0
 order by b desc) to 'limits/return-conflict.csv' (header);
