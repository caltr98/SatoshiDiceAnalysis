-- The sequence rank already omits rejected transactions. Retain the original
-- ranks so a missing transaction for a particular rule leaves a gap.
create temp table bets as
select t.actor,t.seq,e.id,e.bet_vout as vout,e.g,e.b,e.m_num//gcd(e.m_num,e.m_den) as n,
 e.m_den//gcd(e.m_num,e.m_den) as d,coalesce(e.y,-1) as y,e.h,e.pos,e.net,e.price,t.reason,t.outputs
from 'prior/@DIR@/@C@-input.parquet' t join 'ledger/@C@-events.parquet' e using(actor,h,pos)
where e.executed and e.b>0 and e.m_num>0 and e.m_den>0;
select checked(count(*)=(select count(*) from 'ledger/@C@-events.parquet'
 where executed and b>0 and m_num>0 and m_den>0) and count(distinct id)=count(*)
 and count(distinct(actor,seq,vout))=count(*) and min(id)>0 and min(seq)>0
 and countif(y not in (-1,0,1) or g is null or price is null or price<=0)=0,'input coverage') from bets;
copy bets to '@P@.parquet' (compression zstd);
copy (select actor,seq,id,vout,g,b,n,d,y from bets order by actor,seq,vout)
 to '@P@.txt' (delimiter ' ',header false);
copy (select '@C@' as chain,'@S@' as scenario,reason,count(*) flat_inputs,
 countif(y>=0 and n>d) progression_inputs,countif(net is null) missing_net
 from bets group by reason order by reason) to 'results/@S@-@C@-inputs.csv' (header);
