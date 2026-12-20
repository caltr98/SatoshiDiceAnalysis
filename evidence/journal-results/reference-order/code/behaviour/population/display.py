from pathlib import Path
import duckdb
db=duckdb.connect(config={'threads':2,'memory_limit':'4GB','temp_directory':'scratch'})
db.execute(Path('../src/config.sql').read_text())
for sample in ('BTC','BCH-base','BCH','BCH-unresolved'):
    chain=sample.split('-')[0]
    source='../../previous/ledger/BCH' if sample=='BCH-base' else '../../ledger/'+sample
    sql=Path('summary.sql').read_text().replace('@C@',chain).replace('@S@',sample)
    db.execute(sql.replace('@E@',source+'-events.parquet'))
    print(sample,db.sql('FROM report').fetchall(),flush=True)
    if sample in ('BTC','BCH-base'):
        assert db.sql("SELECT * FROM report EXCEPT SELECT * FROM 'expected.csv'").fetchall()==[]
    if chain=='BCH':
        db.execute(f"""COPY (WITH users AS (
          SELECT actor,countif(chain_id='BTC') AS btc,countif(chain_id='BCH') AS bch
          FROM read_parquet(['../../ledger/BTC-events.parquet','{source}-events.parquet'])
          WHERE executed GROUP BY actor)
          SELECT count(*) AS identities,countif(btc>0 AND bch>0) AS on_both,
          countif(btc>0) AS btc_active,countif(bch>0) AS bch_active FROM users)
          TO '{sample}/identities.csv' (HEADER)""")
        if sample=='BCH-base':
            assert db.sql("SELECT on_both FROM 'BCH-base/identities.csv'").fetchone()[0]==24
    sql=Path('../../previous/src/inputs.sql').read_text().replace('@C@',chain)
    sql=sql.replace(f'ledger/{chain}-events.parquet',source+'-events.parquet')
    sql=sql.replace("TO 'history/",f"TO '{sample}/")
    db.execute(sql)
    db.execute('DROP TABLE identities; DROP VIEW events;')
    if sample in ('BTC','BCH-base'):
        assert db.sql(f"FROM '{sample}/{chain}-identity-inputs.csv' EXCEPT FROM '../../previous/history/{chain}-identity-inputs.csv'").fetchall()==[]
