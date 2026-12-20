"""Run one stage in its scenario directory. DuckDB holds all private data."""
from pathlib import Path
import sys
import duckdb

chain, stage = sys.argv[1:]
assert chain in ('BTC', 'BCH')
source = Path(__file__).with_name(stage + '.sql')
with duckdb.connect(config={'threads':2, 'memory_limit':'4GB', 'temp_directory':'spill/tmp', 'preserve_insertion_order':False}) as db:
    db.execute(Path('src/config.sql').read_text())
    for stmt in db.extract_statements(source.read_text().replace('@C@', chain)):
        print(stmt.query[:95], flush=True)
        db.execute(stmt)
