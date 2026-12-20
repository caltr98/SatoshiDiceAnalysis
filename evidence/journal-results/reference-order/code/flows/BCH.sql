create temp table prizes as select payout_txid parent, payment_vout vout, sum(p)::bigint payout
 from '@ledger/BCH.parquet' where executed and p>0 group by all;
create temp table paid as select p.*,o.addr,o.physical from prizes p left join original o using(parent,vout);
select checked(count(*)=count(physical) and count(*)=(select count(*) from original),'new payout outpoints need chain matching') from paid;
select checked(count(*)=0,'misattributed payment component') from paid p join original o using(parent,vout)
 where p.payout<>o.payout;
create view recycled as select parent,vout,payout,physical from paid
 union all select f.parent,p.vout,p.payout,p.physical from read_csv('../previous/figure4/pref.csv',
 header=false,columns={'parent':'VARCHAR','tx':'BIGINT'}) f join '../previous/figure4/BTC_paid.parquet' p on p.parent=f.tx;
