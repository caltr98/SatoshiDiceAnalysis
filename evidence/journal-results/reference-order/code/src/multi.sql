create temp table multi_BTC as
select min(id) as token,bool_and(executed and b is not null) as complete,
 count(distinct b) filter(executed)>1 as varied,
 count(distinct (m_num//gcd(m_num,m_den),m_den//gcd(m_num,m_den)))
 filter(executed and m_num>0 and m_den>0)>1 as mixed_odds, countif(executed) as known
from 'ledger/BTC-events.parquet' where barrier and multi group by actor,h,pos;
copy (select complete,varied,mixed_odds,count(*) as transactions,sum(known) as executed_bets
from multi_BTC group by all order by all) to 'qa/BTC-multi.csv' (header);
copy (select e.era,r.y,m.complete,m.varied,m.mixed_odds,count(*) as successors,
count(r.next_b) as selected,sum(r.raise) as increases,countif(r.next_b is distinct from f.b and f.executed) as mismatched
from 'behaviour/BTC/responses.parquet' r
join 'ledger/BTC-events.parquet' e on e.id=r.id
join multi_BTC m on m.token=r.next_token
join 'ledger/BTC-events.parquet' f on f.id=r.next_token
where r.next_multi group by all order by all) to 'qa/BTC-multi-pairs.csv' (header);
select checked(sum(successors)=(select sum(next_multiple) from 'behaviour/BTC/next.csv') and
 sum(selected)=(select sum(resolved_multiple) from 'behaviour/BTC/next.csv') and sum(mismatched)=0,'BTC multi successors')
from 'qa/BTC-multi-pairs.csv';
create temp table multi_BCH as
select min(id) as token,bool_and(executed and b is not null) as complete,
 count(distinct b) filter(executed)>1 as varied,
 count(distinct (m_num//gcd(m_num,m_den),m_den//gcd(m_num,m_den)))
 filter(executed and m_num>0 and m_den>0)>1 as mixed_odds, countif(executed) as known
from 'ledger/BCH-events.parquet' where barrier and multi group by actor,h,pos;
copy (select complete,varied,mixed_odds,count(*) as transactions,sum(known) as executed_bets
from multi_BCH group by all order by all) to 'qa/BCH-multi.csv' (header);
copy (select e.era,r.y,m.complete,m.varied,m.mixed_odds,count(*) as successors,
count(r.next_b) as selected,sum(r.raise) as increases,countif(r.next_b is distinct from f.b and f.executed) as mismatched
from 'behaviour/BCH/responses.parquet' r
join 'ledger/BCH-events.parquet' e on e.id=r.id
join multi_BCH m on m.token=r.next_token
join 'ledger/BCH-events.parquet' f on f.id=r.next_token
where r.next_multi group by all order by all) to 'qa/BCH-multi-pairs.csv' (header);
select checked(sum(successors)=(select sum(next_multiple) from 'behaviour/BCH/next.csv') and
 sum(selected)=(select sum(resolved_multiple) from 'behaviour/BCH/next.csv') and sum(mismatched)=0,'BCH multi successors')
from 'qa/BCH-multi-pairs.csv';
