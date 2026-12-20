"""Execute private evidence checks with the same DuckDB settings as the panels."""
import sys
import time
from pathlib import Path
import duckdb

db = duckdb.connect(config={"threads":2, "memory_limit":"4GB", "preserve_insertion_order":False})
db.execute("SET temp_directory='spill'; SET enable_progress_bar=false")
db.execute("CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END")
for file in sys.argv[1:]:
    for stmt in db.extract_statements(Path(file).read_text()):
        print(time.strftime('%T'),stmt.query.strip()[:90])
        print(*db.execute(stmt).fetchall(),sep='\n')
print(time.strftime('%T'), "PASS")
