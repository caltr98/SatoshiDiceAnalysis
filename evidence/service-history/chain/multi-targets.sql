-- This inventory is independent of the API. It includes every multi-target deposit transaction.
CREATE TABLE txs AS
 SELECT bet_txid,block_height,min(target_outputs) AS targets,max(target_outputs) AS largest,
    count(*) AS found,min(bet_vout) AS first_vout,max(bet_vout) AS last_vout,sum(sent_sats)::BIGINT AS deposited_sats
 FROM 'history/bch/bch-outpoints.parquet' WHERE target_outputs>1 GROUP BY bet_txid,block_height;
SELECT CASE WHEN count(*)=55120 AND count(DISTINCT bet_txid)=55120 AND sum(targets)=2756803
 AND sum(deposited_sats)=1869741151540 AND bool_and(targets=largest AND targets=found AND first_vout>=0)
 THEN true ELSE error('BCH multiple-target transaction coverage') END FROM txs;
COPY (SELECT bet_txid,block_height,targets,first_vout,last_vout,deposited_sats
 FROM txs ORDER BY block_height,bet_txid) TO 'history/chain/multi-targets.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
