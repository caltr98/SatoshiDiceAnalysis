-- Match unclaimed settlement outputs to the credited first-input address.
-- A corroborating txid and exact per-game operator amount resolve identical claims.
create temp table chosen as
select x.bet_txid,x.bet_vout,x.tx,x.vout,x.h,x.sats,x.kind,x.pay_day,
       x.kind='unknown' and x.exact_count=0 as off_schedule
from 'payments/review.parquet' x join 'previous/ledger/BCH.parquet' b using(bet_txid,bet_vout)
where x.verified and x.kind<>'separate' and b.settlement_txid=x.tx
  and b.settlement_height=x.h and x.h>=b.h and b.payment_vout is null and x.sats>x.d
  and ((x.exact_count=1 and x.submitted_win=x.sats)
    or (x.exact_count>1 and x.submitted_win=x.sats and b.payout_txid_claim=x.tx
        and b.operator_win and b.reported_regular_sats=x.sats and b.reported_bet_sats=x.d)
    or (x.exact_count=0 and x.contenders=1));
select kind,off_schedule,count(*) as bets,sum(sats) as received from chosen group by all;
select checked(count(*)=14557 and count(*)=count(distinct(bet_txid,bet_vout))
and count(*)=count(distinct(tx,vout)) and countif(off_schedule)=10 and countif(kind='ordinary')=40,
'payment or claim not unique') from chosen;
create temp table extra as
select a.bet_txid,a.bet_vout,p.tx,p.vout,p.h,p.ts::date pay_day,p.sats
from chosen a join 'previous/ledger/BCH.parquet' b using (bet_txid,bet_vout)
join 'cash/payments.parquet' p on b.payout_txid_claim=p.tx and p.receiver=b.sender and p.actor=b.actor
where p.sats=a.sats and p.h>a.h and p.payer in (from 'cash/payers.parquet') and p.multi_bet_txid is null;
select checked(count(*)=26 and sum(sats)=138625000 and count(distinct(tx,vout))=26
and count(distinct(bet_txid,bet_vout))=26,'extra payment evidence') from extra;
create temp table credits as
select tx,vout from extra union all select tx,vout from chosen union all
select payout_txid,payment_vout from 'previous/ledger/BCH.parquet' where payment_vout is not null;
select checked(count(*)=count(distinct(tx,vout)), 'overlapping on-chain credit') from credits;
copy chosen to 'payments/selected.parquet' (compression zstd);
copy extra to 'payments/additional.parquet' (compression zstd);
copy (select evidence_status as original_status,kind,off_schedule,count(*) as games,sum(b.d) as sent,sum(x.sats) as received,sum(e.sats) as extras
from chosen x join 'previous/ledger/BCH.parquet' b using(bet_txid,bet_vout)
left join extra e using(bet_txid,bet_vout) group by all order by all) to 'qa/attribution.csv' (header);
