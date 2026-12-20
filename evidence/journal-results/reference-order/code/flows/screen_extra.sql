create temp table chosen as from '../payments/selected.parquet' where not off_schedule;
select kind,count(*),count(s.tx),sum(s.sats),count(distinct s.tx)
 from chosen c left join 'spends.parquet' s on c.tx=s.parent and c.vout=s.vout group by kind;
select checked(count(*)=14547 and countif(c.sats<>e.physical)=0 and count(e.addr)=14547,'game payment mismatch')
 from chosen c left join 'evidence.parquet' e on c.tx=e.parent and c.vout=e.vout;
select checked(count(*)=0,'missing wager inputs') from chosen c
 anti join '../previous/figure4/BCH_users.parquet' u on c.bet_txid=u.tx
 anti join 'new_funding.parquet' f on c.bet_txid=f.tx;
select checked(count(*)=0,'no original accepted payment') from '../payments/selected.parquet' c
 join '../previous/ledger/BCH.parquet' b using(bet_txid,bet_vout)
 where c.off_schedule and (b.b is not null or b.p is not null) and b.executed;
select count(*) as off_schedule, count(distinct bet_txid) as transactions
 from '../payments/selected.parquet' where off_schedule;
select count(distinct bet_txid) as extra_transactions_if_accepted
 from '../payments/selected.parquet' x anti join chosen using(bet_txid)
 anti join '../previous/figure4/BCH_users.parquet' u on x.bet_txid=u.tx where x.off_schedule;
select count(*),count(distinct parent) from 'new_funding.parquet' f
 semi join chosen c on c.bet_txid=f.tx anti join '../previous/figure4/BCH_sources.parquet' using(parent)
 anti join 'new_parent.parquet' using(parent);
select checked(count(*)=0,'missing recipient or wrong actor') from 'evidence.parquet' e
 left join (from 'new_nodes.parquet' union all from '../previous/figure4/alternatives/BCH_nodes.parquet') n using(addr)
 where n.actor is distinct from e.actor;
