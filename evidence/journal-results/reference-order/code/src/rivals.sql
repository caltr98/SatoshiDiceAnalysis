create temp table x as
with matched as (select *,countif(sats=submitted_win) over(partition by spend_hash,vout) as exact_count,count(*) over(partition by spend_hash,vout) as contenders from 'payments/candidates.parquet' where prior_claim is null)
select bet_txid,bet_vout,actor,sender,spend_hash tx,vout,sats,'unknown' kind, d,submitted_win,exact_count,contenders,spend_height paid_h from matched
union all
select w.bet_txid,w.bet_vout,b.actor,w.sender,w.tx,w.vout,w.sats,if(w.ordinary_spend,'ordinary','separate'),b.d,b.standard_win,1,1,w.paid_h
from 'cash/withheld41.parquet' w join 'cash/base.parquet' b using(bet_txid,bet_vout) where exact;
create temp table related as
select x.*,b.multi other_multi,b.executed other_ex,b.d other_d,b.p other_paid,b.net other_net,b.status other_status,b.bet_txid is not null has_other,b.sched_win=x.sats or b.d=x.sats competing_amount
from x join 'previous/ledger/BCH.parquet' b on x.tx=b.settlement_txid and b.actor=x.actor and (x.bet_txid,x.bet_vout)<>(b.bet_txid,b.bet_vout);
select kind,other_multi,other_ex,other_status,competing_amount, count(*) as pairs, countif(other_paid>0),countif(other_net is null),count(distinct (tx,vout)) as actual from related group by all order by pairs desc;
select kind,count(*),countif(p.actor=x.actor),countif(p.receiver=x.sender), countif(p.payer in (from 'cash/payers.parquet')),countif(p.h=x.paid_h),countif(p.sats=x.sats) from x left join 'cash/payments.parquet' p using (tx,vout) group by all;
select kind,contenders,exact_count,count(*),countif(sats=submitted_win),count(distinct (tx,vout)) from x group by all;
select kind,other_status,other_d,other_paid,other_net,d,submitted_win,sats from related where not other_multi limit 18;
copy (select x.*,p.h,p.ts::date pay_day,p.actor=x.actor and p.receiver=x.sender and p.sats=x.sats and p.payer in (from 'cash/payers.parquet') verified, exists(select 1 from related r where r.tx=x.tx and r.vout=x.vout and not r.other_multi) as shared_single
from x left join 'cash/payments.parquet' p using(tx,vout)) to 'payments/review.parquet' (compression zstd);
