"""Run one stage from validation/review-12/histories on Satoshi."""
from pathlib import Path
import sys
import duckdb

chain, stage = sys.argv[1:]
assert chain in ('BTC', 'BCH')
for directory in ('scratch', 'results'):
    Path(directory).mkdir(exist_ok=True)
text = Path('inputs.sql').read_text() + Path(stage + '.sql').read_text()
with duckdb.connect(config={'threads':2, 'memory_limit':'4GB', 'temp_directory':'scratch', 'preserve_insertion_order':False}) as db:
    for stmt in db.extract_statements(text.replace('@C@', chain)):
        print(chain, stage, stmt.query.strip()[:65], flush=True)
        db.execute(stmt)
