"""Execute one private DuckDB stage from the run root."""
import sys
import time
from pathlib import Path
import duckdb

scenario, chain, stage = sys.argv[1:]
assert scenario in ('reference','latest','shuffled') and chain in ('BTC','BCH')
folder = 'strategy' if scenario=='reference' else scenario
prefix = f'{scenario}/{chain}'
Path(scenario).mkdir(exist_ok=True)
Path('results').mkdir(exist_ok=True)
source = Path('code',stage+'.sql').read_text()
for tag,value in [('P',prefix), ('C',chain), ('DIR',folder), ('S',scenario)]:
    source = source.replace('@'+tag+'@',value)
with duckdb.connect(config={'threads':2,'memory_limit':'4GB','temp_directory':'spill','preserve_insertion_order':False}) as db:
    db.execute("create macro checked(ok,msg) as if(coalesce(ok,false),true,error(msg))")
    for stmt in db.extract_statements(source):
        print(prefix,stage,stmt.query.strip()[:65],flush=True)
        db.execute(stmt)
