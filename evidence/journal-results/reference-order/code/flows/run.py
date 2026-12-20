"""Run the same two panels on the original and revised ledgers."""
import sys
import time
from pathlib import Path

import duckdb

run, chain = sys.argv[1:]
source = "../previous/ledger" if run == "previous" else "../ledger"
db = duckdb.connect(config={"threads": 2, "memory_limit": "4GB", "preserve_insertion_order": False})
db.execute("SET temp_directory='spill'; SET enable_progress_bar=false")
db.execute("CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END")


def run_sql(script):
    sql = Path(script + ".sql").read_text().replace("@chain", chain)
    sql = sql.replace("@ledger", source).replace("@run", run)
    for statement in db.extract_statements(sql):
        print(time.strftime("%T"), statement.query.strip()[:80])
        print(*db.execute(statement).fetchall(), sep="\n")


print(run, chain, "DuckDB", duckdb.__version__, db.execute("SELECT current_setting('threads'),current_setting('memory_limit')").fetchone())
run_sql("inputs")
if run == "revised" and chain == "BCH":
    run_sql("extra")
for stage in (chain, "coverage", "categories", "bounds", "controls"):
    run_sql(stage)
run_sql("audit")
if run == "previous":
    run_sql("reproduce")
print(time.strftime("%T"), run, chain, "PASS")
