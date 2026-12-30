-- The chain linkage is possible independently of any API responses.
COPY (SELECT bet_txid,bet_vout,block_height,sent_sats,address FROM 'history/bch/bch-outpoints.parquet'
 WHERE target_outputs>1) TO 'history/chain/bch-keys.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
SELECT CASE WHEN count(*)=2756803 AND count(DISTINCT bet_txid)=55120 AND sum(sent_sats)=1869741151540
 THEN true ELSE error('multi-output key projection') END FROM 'history/chain/bch-keys.parquet';
