CREATE TABLE target_tx AS FROM 'history/chain/multi-targets.parquet' WHERE block_height<=845676;
SELECT checked(count(*)=52892 AND count(DISTINCT bet_txid)=52892 AND sum(targets)=2659345,
 'pre-existing export target inventory') FROM target_tx;
CREATE VIEW chain AS FROM read_parquet('../../../../incoming/bigquery/bch_transactions_478559_845676-*.parquet');
SELECT checked(count(*)=4694,'missing exported source shard')
 FROM glob('../../../../incoming/bigquery/bch_transactions_478559_845676-*.parquet');
