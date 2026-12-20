"""Run from validation/review-12/placebo under the project's shared lock."""
import sys
import duckdb

chain = sys.argv[1]
assert chain in ('BTC', 'BCH')
db = duckdb.connect()
db.execute("set threads=2; set memory_limit='4GB'; set preserve_insertion_order=false")
source = '../../bet-matching'
db.execute(f"""
create temp table x as
 select r.actor,r.seq,r.id,r.vout,r.g,r.b,r.n,r.d,r.y,r.h,r.pos,r.net is not null as paid,
    dense_rank() over(order by e.era,e.prob_lo,e.prob_hi,r.g,r.n,r.d) as regime,
    ('{chain}'='BTC' and e.day<date '2013-01-03') as shared,
    e.prob_lo as low,e.prob_hi as high
 from '{source}/reference/{chain}.parquet' r
 join '{source}/ledger/{chain}-events.parquet' e using(id,actor,h,pos)
""")
assert db.sql("select count(*)=count(distinct id) and bool_and(low>0 and high>=low and high<=1) from x").fetchone()[0]
assert db.sql("select count(*) from x").fetchone()==db.sql(f"select count(*) from '{source}/reference/{chain}.parquet'").fetchone()
db.execute(f"""
copy (select actor,seq,id,vout,g,b,n,d,y,h,pos,paid::int,regime,shared::int
 from x order by actor,seq,vout) to '{chain}.bets' (delimiter ' ',header false);
copy (select h,src,dst from '{source}/prior/previous/order/{chain}-pairs.parquet'
 order by h,src,dst) to '{chain}.edges' (delimiter ' ',header false);
copy (select '{chain}' as chain,count(*) as shared_transactions, sum(bets) as shared_bets,
 countif(impossible) as inconsistent_transactions,coalesce(sum(bets) filter(impossible),0) as inconsistent_bets
 from (select h,pos,count(*) bets, coalesce(max(low) filter(y=0)>=min(high) filter(y=1),false) as impossible
 from x where shared group by h,pos having count(*)>1))
 to '{chain}-shared.csv' (header true);
""")
