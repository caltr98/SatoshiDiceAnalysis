-- Preserve all spends referring to any output of a target transaction, including change.
-- The exact outpoint inventory removes change in the final reconciliation.
COPY (
 WITH vins AS (
    SELECT hash AS spend_hash,block_number::INTEGER AS spend_height,
        unnest(list_transform(inputs,i->struct_pack(vin:=i.index,prev:=i.spent_transaction_hash,
            vout:=i.spent_output_index,amount:=i.value::BIGINT))) AS v
    FROM chain
 )
 SELECT v.prev AS bet_txid,v.vout::INTEGER AS bet_vout,v.amount AS prev_sats,
        spend_hash,spend_height,v.vin::INTEGER AS spend_vin
 FROM vins JOIN target_tx ON v.prev=bet_txid
) TO 'history/chain/bch-early-spends.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
