SELECT checked(count(*)=135 AND count(DISTINCT source_file)=135,'shard identity')
 FROM 'history/chain/tmp/late/transactions_*.checked_files.parquet';
COPY (FROM 'history/chain/tmp/late/transactions_*.spends.parquet')
 TO 'history/chain/bch-late-spends.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
COPY (FROM 'history/chain/tmp/late/transactions_*.payouts.parquet')
 TO 'history/chain/bch-late-paid.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
COPY (FROM 'history/chain/tmp/late/transactions_*.checked_files.parquet' ORDER BY first_height)
 TO 'history/qa/bch-late-files.csv' (HEADER);
