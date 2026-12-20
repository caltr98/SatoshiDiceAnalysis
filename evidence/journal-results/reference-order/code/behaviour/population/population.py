from pathlib import Path
import sys
import duckdb

sample=sys.argv[1]
assert sample in ('BTC','BCH-base','BCH','BCH-unresolved')
chain=sample.split('-')[0]
source='../../previous/ledger/BCH' if sample=='BCH-base' else '../../ledger/'+sample
Path(sample).mkdir(exist_ok=True)
db=duckdb.connect(config={'threads':2,'memory_limit':'4GB','temp_directory':'scratch'})
db.execute(Path('../src/config.sql').read_text())
db.execute(f"CREATE VIEW all_events AS FROM '{source}-events.parquet'")
sql=Path('../../previous/src/population.sql').read_text().replace('@C@',chain).replace('@OUT@',sample)
# Project unused inputs out of the largest temporary table.
query,body=sql.split('SELECT checked(',1)
columns='id,actor,game,era,day,multi,y,b,d,net,price,stake_value,net_value,other_value,known,calibrated,advertised,scheduled,no_fee_net,rule_net,cash_net,cash_value,alt_net,p,f,r,a,prob,prob_lo,prob_hi'
definition=query.split(' AS',1)[1].strip().rstrip(';')
db.execute(f'CREATE TEMP TABLE m AS SELECT {columns} FROM ({definition})')
db.execute('SELECT checked('+body)
db.execute(f"""COPY (SELECT game,wagers AS bets,gap_pp FROM '{sample}/calibration.csv' WHERE era IS NULL ORDER BY game)
 TO '{sample}/{chain}-calibration.csv' (HEADER)""")
db.execute(f"""SELECT checked(count(*)=count(DISTINCT game) AND sum(bets)=(SELECT countif(calibrated) FROM m),
 'missing or duplicated address') FROM '{sample}/{chain}-calibration.csv'""")
print(db.sql(f"FROM '{sample}/population.csv' WHERE cohort='all'").fetchall())
