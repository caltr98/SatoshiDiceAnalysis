import sys
import duckdb

chain=sys.argv[1]
assert chain in ('BTC','BCH')
db=duckdb.connect(config={'threads':2,'memory_limit':'4GB','preserve_insertion_order':False,'temp_directory':'strategy/spill'})
db.execute(f"create view ledger as from 'ledger/{chain}-events.parquet'")
db.execute("create temp table nodes as select actor,h,pos,min(id) token from ledger where barrier group by all")
db.execute(f"create view closure as from 'previous/order/{chain}-pairs.parquet'")
print(db.sql("select executed,barrier,count(*),count(y),count(net),countif(actor is null),min(h),max(h) from ledger group by all order by all").fetchall())
assert db.sql("select count(*)=count(distinct (h,pos)) and countif(actor is null or h is null or pos is null)=0 from nodes").fetchone()[0]
if chain=='BTC':
    assert db.sql('select countif(src>=dst)=0 from closure').fetchone()[0]
    db.execute("copy (select *,pos seq from nodes) to 'strategy/BTC-order.parquet' (compression zstd)")
print('transactions',db.sql("select count(*) from nodes").fetchone()[0])
if chain=='BCH':
    from pathlib import Path
    import subprocess
    db.execute("create macro checked(ok,msg) as case when coalesce(ok,false) then true else error(msg) end")
    db.execute(Path('strategy/BCH-order.sql').read_text())
    with open('strategy/BCH-edges.txt') as src, open('strategy/BCH-ranks.txt','w') as dst:
        subprocess.run(['strategy/kahn'],stdin=src,stdout=dst,check=True)
    db.execute(Path('strategy/BCH-check.sql').read_text())
    print('affected blocks',db.sql("select count(*) from changed").fetchone()[0])
