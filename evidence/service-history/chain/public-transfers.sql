CREATE TABLE reported AS
WITH post AS (
 SELECT url, regexp_extract_all(body,'Game ID ([0-9]+)',1) AS ids,regexp_extract_all(body,'[a-f0-9]{64}') AS txids
 FROM read_csv('announcements/cache/5551174.tsv',header=true,delim='\t',quote='',all_varchar=true)
 WHERE msg='65896829'
)
SELECT url,unnest(ids)::BIGINT AS game_id,unnest(txids) AS prize_txid FROM post;
SELECT checked(count(*)=2 AND count(DISTINCT prize_txid)=2,'October announcements') FROM reported;
-- Locate the two source files by hash before asking DuckDB to decode any payment outputs.
SET VARIABLE archives = (
 SELECT list(DISTINCT filename)
 FROM read_parquet('../bch-refresh-980113/history/transactions_*.parquet',filename=true)
 WHERE hash IN (SELECT prize_txid FROM reported)
);
CREATE TABLE payments AS
SELECT hash, block_number,block_timestamp,outputs FROM read_parquet(getvariable('archives'))
WHERE hash IN (SELECT prize_txid FROM reported);
SELECT checked(count(DISTINCT hash)=2 AND count(*)=2,'October transaction count') FROM payments;
COPY (
 SELECT r.game_id,r.prize_txid,p.block_number,p.block_timestamp::TIMESTAMP AS utc,
        o.unnest.index AS vout,o.unnest.value AS output_sats,o.unnest.addresses AS destinations,
        r.url, 'operator attribution only, destination not established' AS connection
 FROM payments p JOIN reported r ON p.hash=r.prize_txid, unnest(p.outputs) o ORDER BY game_id,vout
) TO 'history/chain/public-transfers.csv' (HEADER);
