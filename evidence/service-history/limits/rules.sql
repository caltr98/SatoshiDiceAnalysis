-- Historical limits for continuation under the permissive rule selected by the author.
-- The primary bet ledger stays unchanged. All integer limits are internal calculation inputs.
create macro ck(v,m) as if(coalesce(v,false),true,error(m));
create temp table caps as select g,game as address,
 max(maximum_stake_sats) earlier,min(maximum_stake_sats) later
 from (select distinct g,game from 'ledger/BCH-unresolved-events.parquet') t
 join 'history/bch/bch-menu.csv' m on t.game=m.address group by all;
create temp table raw as
 select l.*,e.d,e.b,e.p,e.f,e.day,e.price,e.executed,e.status,e.money_status,e.h as eh,e.g as eg,
 coalesce(e.executed and e.d>e.b and e.money_status='capped_stake_refund'
 and e.p+e.f=e.d-e.b+floor(e.b*l.multiplier)::bigint,false) as cap_payment,
 coalesce(e.executed and e.p>0,false) as return_seen
 from 'limits/evidence.parquet' l join 'ledger/BCH-unresolved-events.parquet' e using(bet_txid,bet_vout);
select ck(count(*)=4504944 and count(distinct(bet_txid,bet_vout))=count(*) and countif(h<>eh or g<>eg or d<>sent_sats)=0,'unmatched limits and ledger') from raw;
create temp table empirical as
select g,max(b) filter(where cap_payment and h<=568537) early_cap,
 max(b) filter(where return_seen and h<=568537) early_paid,
 max(played_sats) filter(where recorded and h<=568537) early_record,
 min(h) filter(where (capped or cap_payment) and h>627750 and coalesce(played_sats,b)=later) new_cap_h
 from raw group by g;
-- Restrict early ceilings only where the price and the returned excess identify a cap
-- consistent with verified play. The 1.31x game includes contradictory returns in a single block.
create temp table ceilings as
select c.*,e.* exclude(g),case when early_cap>=greatest(early_paid,early_record)
 then early_cap else earlier end as first_hi,least(new_cap_h,640933) as new_h
 from caps c join empirical e using(g);
select ck(count(*)=11 and countif(first_hi is null or new_h is null)=0,'ceiling coverage') from ceilings;
create macro floor_at(h) as case when h<578372 then 50000 when h<=627750 then 1000000 else 100000 end;
create macro cap_at(h,x,old_h,old_cap,small_cap) as case when h<=568537 then x when h<old_h then old_cap else small_cap end;
create temp table a as
 select r.*,c.new_h,floor_at(h) as policy_min,cap_at(h,c.first_hi,c.new_h,r.earlier,r.later) policy_max,
 case when h<=568537 then 'original' when h<578372 then 'before_rejections'
 when h<600580 then 'minimum_rejections' when h<=627750 then 'first_menus'
 when h<640933 then 'spring_change' else 'later_menus' end period_id
 from raw r join ceilings c using(g);
copy (select g,address,early_cap,early_paid,early_record,first_hi,earlier,later,new_cap_h,new_h
 from ceilings order by g) to 'limits/ceiling-evidence.csv' (header);
copy (select g,period_id,regime,c as minimum_candidate_sats,count(*) as outputs,
 countif(recorded) as operator_rows,countif(recorded and played_sats<c) as accepted_below_candidate,
 countif(rejected and sent_sats>=c) as improperly_admitted,countif(is_paid and sent_sats<c) as paid_below_candidate,
 countif(return_seen and b<c) as positive_ledger_below_candidate,
 countif(executed and p=0 and b<c) as zero_payment_below_candidate
 from a cross join (values(50000),(100000),(1000000)) x(c)
 group by all order by 1,2,3,4) to 'limits/minimum-comparison.csv' (header);
copy (select g,period_id,regime,z as cap_candidate_sats,count(*) as outputs,
 countif(recorded and played_sats>z) as recorded_above,countif(capped and played_sats<>z) as cap_mismatches,
 countif(return_seen and b>z) as payments_above,countif(cap_payment and b<>z) as implied_cap_mismatches
 from a join (select g,earlier z from ceilings union select g,later from ceilings union select g,b from raw where cap_payment) c using(g)
 group by all order by 1,2,3,4) to 'limits/maximum-comparison.csv' (header);
copy (select period_id,count(*) as outputs,countif(recorded) as recorded_n,countif(capped) as caps,countif(rejected) as rejections,
 countif(recorded and (played_sats<policy_min or played_sats>policy_max)) as record_violations,
 countif(rejected and sent_sats>=policy_min) as bad_rejections,countif(capped and played_sats<>policy_max) as bad_caps,
 countif(is_paid) as direct_paid,countif(exact_paid) as at_rate,countif(exact_paid and sent_sats not between policy_min and policy_max) as exact_violations,
 countif(return_seen) as with_return,countif(return_seen and b not between policy_min and policy_max) as outside_paid,
 countif(cap_payment) as caps_from_returns,countif(cap_payment and b<>policy_max) as lower_implied_caps,
 countif(executed and b<policy_min) as ledger_below,countif(executed and b>policy_max) as ledger_above
 from a group by period_id order by min(h)) to 'limits/reconciliation.csv' (header);
copy (select h,game_id,g,bet_txid,bet_vout,day,multiplier,round(d::hugeint*price/1e20,2) as sent_usd,
 round(coalesce(played_sats,b)::hugeint*price/1e20,2) as stake_usd,round(p::hugeint*price/1e20,2) as paid_usd,
 round(f::hugeint*price/1e20,2) as returned_excess_usd,round(policy_min::hugeint*price/1e20,2) as minimum_usd,
 round(policy_max::hugeint*price/1e20,2) as ceiling_usd,capped,cap_payment,rejected,recorded,is_paid
 from a where capped or cap_payment or rejected or game_id in(2355,138258,915308,946144,982652) order by h,game_id) to 'limits/events-usd.csv' (header);
copy (select h,game_id,g,bet_txid,bet_vout,day,capped,cap_payment,recorded,rejected,executed,return_seen,status,money_status,
 case when b<policy_min then 'below' when b>policy_max then 'above' else 'implied cap' end as difference
 from a where (executed and b not between policy_min and policy_max) or (cap_payment and b<>policy_max) or
 (recorded and played_sats not between policy_min and policy_max) or (rejected and sent_sats>=policy_min)
 order by h) to 'limits/exceptions.parquet' (compression zstd);
create macro old_menu(c) as table
 select * from read_csv('../continuation-v2/'||c||'-menu.txt',delim=' ',auto_detect=false,header=false,
 columns={'lo':'INT','hi':'INT','g':'INT','num':'BIGINT','den':'BIGINT','floor0':'BIGINT','rate_exact':'INT'});
create temp table bchmenu as
 with edges as (select lo hh from old_menu('BCH') union select 980114 union select 578372 union select new_h from ceilings),
 spans as (select hh,lead(hh) over(order by hh)-1 as last_h from edges)
 select hh as lo,last_h as hi,m.g,m.num,m.den,floor_at(hh) as minimum,
 cap_at(hh,c.first_hi,c.new_h,c.earlier,c.later) as ceiling,m.rate_exact from spans s
 join old_menu('BCH') m on s.hh between m.lo and m.hi join ceilings c on m.g=c.g where last_h is not null;
create temp table btcmax as select betting_address,max(maximum_stake_sats::bigint) as cap from
 read_csv('history/register/btc-rules.csv',all_varchar=true)
 where component='menu_snapshot' and maximum_stake_sats::bigint>0 group by betting_address;
create temp table btcdata as select g,game,max(b) as largest,min(b) as smallest from 'ledger/BTC-events.parquet' where executed group by all;
copy (select g,game,cap,largest,smallest from btcdata join btcmax on game=betting_address order by g) to 'limits/btc-input.csv' (header);
select ck(count(*)=27 and countif(largest>cap)=0,'BTC maxima') from btcdata join btcmax on game=betting_address;
create temp table btcmenu as select m.lo,m.hi,m.g,m.num,m.den,m.floor0 as minimum,cap as ceiling,m.rate_exact
 from old_menu('BTC') m join btcdata d using(g) join btcmax on d.game=betting_address;
select ck(countif(ceiling<minimum or minimum<1 or num<=den or 87360000000%den<>0)=0,'invalid menu values') from
 (from btcmenu union all from bchmenu);
copy (from bchmenu order by lo,g) to 'limits/BCH-menu.txt' (header false,delimiter ' ');
copy (from btcmenu order by lo,g) to 'limits/BTC-menu.txt' (header false,delimiter ' ');
copy (select distinct w.id,case when e.b<policy_min then 'below' when e.b>policy_max then 'above' else 'other' end as category
 from 'ledger/BCH-unresolved-events.parquet' e join a on a.bet_txid=e.bet_txid and a.bet_vout=e.bet_vout
 join '../BCH.parquet' w on e.actor=w.actor and e.h=w.h and e.pos=w.pos
 where e.executed and e.barrier and w.ok and e.b not between policy_min and policy_max)
 to 'limits/ledger-affected.parquet';
copy (with touched as (
 select s.opening,bool_or(category='below') as small,bool_or(category='above') as large
 from 'BCH-steps.parquet' s join 'limits/ledger-affected.parquet' x using(id) group by s.opening)
 select r as rule,t.state,count(*) as total,countif(small) as includes_below,countif(large) as includes_above,
 countif(small or large) as affected from 'BCH-tracks.parquet' t left join touched using(opening)
 cross join range(4) k(r) where r=0 or t.flags&(1<<greatest(0,r::int-1))>0 group by all order by 1,2)
 to 'limits/retained-ledger.csv' (header);
