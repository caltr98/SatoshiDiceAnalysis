import sys
from pathlib import Path
import duckdb

sample=sys.argv[1]
assert sample in ('BTC','BCH','BCH-unresolved')
chain=sample.split('-')[0]
Path(sample).mkdir(exist_ok=True)
db=duckdb.connect(config={'threads':2,'memory_limit':'4GB','temp_directory':'scratch'})
db.execute(Path('src/config.sql').read_text())

def route(sql):
    sql=sql.replace('@C@',chain)
    sql=sql.replace(f"'../ledger/{chain}",f"'../ledger/{sample}")
    return sql.replace(f"'{chain}/",f"'{sample}/")

def execute(source):
    print(source,flush=True)
    db.execute(route(Path(source).read_text()))

def reuse_sql():
    sql=Path(f'../previous/src/reuse-{chain}.sql').read_text()
    sql=sql.replace(f'ledger/{chain}-first-wins.parquet',f'{chain}/first-wins.parquet')
    sql=sql.replace("'ledger/","'../ledger/").replace("'order/","'../previous/order/")
    return sql.replace("'audit/","'../previous/audit/").replace("TO 'history/",f"TO '{chain}/")

for stage in sys.argv[2:]:
    if stage=='reuse':
        print('prize reuse',flush=True)
        db.execute(route(reuse_sql()))
    else:
        execute(stage+'.sql')
