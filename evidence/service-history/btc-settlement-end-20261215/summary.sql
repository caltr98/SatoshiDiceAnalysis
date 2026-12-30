create view hashes as from read_csv('TxHash.gz',compression='gzip',header=false,columns={'hash':'VARCHAR','num':'BIGINT'});
create view names as from read_csv('Addr.csv', header=false, columns={'name':'VARCHAR','num':'BIGINT'});
create view f as from '../../generated/identity-980113/SatoshiDiceAnalysis/evidence/satoshidice/btc-fairness-wagers/btc-fairness-wager-events.parquet';
create view game as select address, less_than from '../../SatoshiDiceAnalysis/evidence/combined-analysis/combined-dice-chances.parquet' where chain_id='BTC';
create table history as
select e.*,p.hash payment,s.hash spend,returned[1][2] paid,
case when sid is null then 'unspent at 762260'
     when sb>414707 then 'June 2017 collection'
     when len(returned)<>1 then 'unresolved'
     when paid=stake or paid=stake-10000 then 'refund-like'
     else 'non-refund candidate' end as observation
from evidence e left join hashes p on p.num=e.id left join hashes s on s.num=e.sid;
create table late as
select h.*,f.blockchain_win,f.payout_sats,f.event_id
from history h left join f on f.bet_txid=h.payment and f.bet_vout=h.idx
where h.b>414702 or h.sb>414707;
copy (select address,payment,idx,dt as payment_utc,b,stake,n as targets_in_payment,spend,sdt as spend_utc,sb,nt as target_inputs,no_out,observation,blockchain_win,payout_sats
from late order by b,id,idx) to 'later-payments-and-sweeps.csv' (header);
copy (select distinct sdt as utc,sb as height,spend,nt as target_inputs,no_out as outputs,
(select count(distinct sa) from spends s where s.sid=l.sid) as distinct_targets,
(select sum(val) from spends s where s.sid=l.sid) as input_sats,
count(*) filter(where b>414702) over(partition by sid) as later_payments,
count(event_id) over(partition by sid) as retained,
list_transform(vout,x->x[2]) as output_sats
from late l where sb>414707 order by sb) to 'sweeps.csv' (header);
copy (select address,payment,idx,dt as payment_utc,stake,spend,sdt as spend_utc,paid,observation
from history where dt>'2016-05-09 21:20:48' and b<=414702 order by b,id,idx) to 'after-announcement.csv' (header);
create view final_direct as
select address,dt as payment_utc,sdt as settlement_utc,payment,idx,spend,stake,paid from history
where observation='non-refund candidate'
qualify row_number() over(partition by address order by sb desc,sid desc)=1;
create view extra as from read_csv('extra.txt', delim=' ',header=false,columns={'key_id':'BIGINT','hash':'VARCHAR'});
create view old_hashes as from read_csv('old.txt', delim=' ',header=false,columns={'key_id':'BIGINT','hash':'VARCHAR'});
create view old as
select e.address,e.dt,e.sdt,p.hash,e.idx,s.hash,e.stake,e.returned[1][2]
from early e join old_hashes p on p.key_id=e.id join old_hashes s on s.key_id=e.sid
where e.b<=306727 and len(e.returned)=1 and e.returned[1][2] not in (e.stake,e.stake-10000);
copy (with lastgame as (from final_direct union all from old where address not in (select address from final_direct)),
counts as (select address,count(*) filter(where b>414702) later_payments,count(*) filter(where b>414702 and sid is null) unspent,
count(*) filter(where b>414702 and sb>414707) collected,
max(sdt) filter(where observation='refund-like') as last_refund_like_since_306728_utc
from history group by address)
select g.address,l.payment_utc,l.settlement_utc,l.stake,l.paid,c.later_payments,c.collected,c.unspent,
c.last_refund_like_since_306728_utc,l.payment,l.idx,l.spend
from game g join counts c using(address) left join lastgame l using(address) order by g.less_than desc) to 'addresses.csv' (header);
