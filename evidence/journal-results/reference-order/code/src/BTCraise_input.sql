create temp table m as select s.whole_key,s.position,s.token,s.h,s.b,s.y,z.n,z.d
from 'strategy/BTC-members.parquet' s join 'strategy/BTC-player.parquet' z using(token)
where s.rule=2 and s.gaps=0;
select checked(count(*)=count(distinct token) and countif(y not in (0,1) or n<=d or b<=0)=0,'M membership and rates') from m;
copy (select whole_key,position,h,b,y,n,d from m order by whole_key,position)
to 'raises/BTC.steps' (delimiter ' ',header false);
copy (select a.whole_key,a.position,b.position from
'baseline/invariant-streaks-20261216/reference/BTC/paths.parquet' p join m a on a.token=p.src join m b on b.token=p.dst
where a.whole_key=b.whole_key order by a.whole_key,a.position,b.position)
to 'raises/BTC.edges' (delimiter ' ',header false);
