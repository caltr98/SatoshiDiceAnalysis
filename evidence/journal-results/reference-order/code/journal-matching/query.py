from pathlib import Path
import sys
import duckdb

chain=sys.argv[1]
assert chain in ('BTC','BCH')
with duckdb.connect(config={'threads':2,'memory_limit':'4GB','preserve_insertion_order':False,'temp_directory':'spill/tmp'}) as db:
    db.execute(Path('src/config.sql').read_text())
    for name in sys.argv[2:]:
        for stmt in db.extract_statements(Path(name+'.sql').read_text().replace('@C@',chain)):
            if name in ('variants','variant_members') and 'create temp table player_alt' in stmt.query:
                for macro in db.extract_statements(Path('nodes.sql').read_text()):
                    if 'create macro' in macro.query:
                        db.execute(macro)
            print(stmt.query[:100],flush=True)
            db.execute(stmt)
