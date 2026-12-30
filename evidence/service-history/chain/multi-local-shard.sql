CREATE OR REPLACE TEMP VIEW chain AS FROM read_parquet(getvariable('shard'));
INSERT INTO checked_files SELECT getvariable('shard'),min(block_number),max(block_number),
 count(DISTINCT block_number),count(*) FROM chain;
CREATE OR REPLACE TEMP TABLE matches AS
 WITH vins AS (
    SELECT hash AS spend_hash,block_number::INTEGER AS spend_height,
        unnest(list_transform(inputs,i->struct_pack(vin:=i.index,prev:=i.spent_transaction_hash,
            vout:=i.spent_output_index,amount:=i.value::BIGINT))) AS v
    FROM chain
 )
 SELECT v.prev AS bet_txid,v.vout::INTEGER AS bet_vout,v.amount AS prev_sats,
        spend_hash,spend_height,v.vin::INTEGER AS spend_vin
 FROM vins JOIN target_tx ON v.prev=bet_txid;
INSERT INTO spends FROM matches;
INSERT INTO payouts
 SELECT t.hash AS spend_hash,t.block_number::INTEGER AS spend_height,
        list_transform(t.outputs,o->struct_pack(vout:=o.index::INTEGER,
            recipients:=o.addresses,sats:=o.value::BIGINT)) AS paid
 FROM chain t SEMI JOIN matches m ON t.hash=m.spend_hash;
