"""Build the comparison from aggregates alone. Run from the analysis root."""
from pathlib import Path
import duckdb

with duckdb.connect(config={'threads':2,'memory_limit':'4GB'}) as db:
    db.execute("create macro checked(ok,msg) as if(coalesce(ok,false),true,error(msg))")
    for stmt in db.extract_statements(Path('code/compare.sql').read_text()):
        db.execute(stmt)
        if stmt.type.name=='SELECT':
            assert db.fetchall()==[(True,)]
    print("Aggregate comparisons and checks passed.")
