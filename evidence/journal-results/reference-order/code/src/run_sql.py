"""Run one journal stage and print aggregate checks."""
import sys
from pathlib import Path
import duckdb

def report(connection, query):
    data = connection.execute(query)
    if data.description and data.description[0][0] != "Count":
        print([c[0] for c in data.description])
        print(*data.fetchmany(40), sep="\n")

def run(name):
    with duckdb.connect(config={"threads": 2, "memory_limit": "4GB", "temp_directory": "scratch"}) as db:
        db.execute("CREATE MACRO checked(ok,msg) AS IF(COALESCE(ok,false),true,error(msg))")
        for statement in db.extract_statements(Path("src", name + ".sql").read_text()):
            report(db, statement)

if __name__ == "__main__":
    run(sys.argv[1])
