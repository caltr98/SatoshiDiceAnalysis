-- Read payment outputs for each unique spender, irrespective of operator coverage.
COPY (
 SELECT t.hash AS spend_hash,t.block_number::INTEGER AS spend_height,
        list_transform(t.outputs,o->struct_pack(vout:=o.index::INTEGER,
            recipients:=o.addresses,sats:=o.value::BIGINT)) AS paid
 FROM chain t SEMI JOIN tx_list x USING(hash)
) TO 'history/chain/bch-early-paid.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
COPY (
 WITH outs AS (
   SELECT hash,block_number,block_timestamp,unnest(list_transform(outputs,
     o->struct_pack(vout:=o.index,recipients:=o.addresses,sats:=o.value::BIGINT))) AS p
   FROM chain WHERE block_number>=(SELECT min(block_height) FROM addressees)
 )
 SELECT a.game_id,a.bet_txid,a.bet_vout,a.block_height,a.regular_payout_sats,t.hash AS payment_txid,
        t.block_number AS payment_height,t.block_timestamp AS paid_at,t.p.vout AS payment_vout,t.p.recipients
 FROM outs t JOIN addressees a ON t.p.sats=a.regular_payout_sats
 WHERE t.block_number>=a.block_height AND list_has_any(t.p.recipients,a.owners)
 ORDER BY game_id,payment_height,payment_txid,payment_vout
) TO 'history/qa/bch-amount-candidates.csv' (HEADER);
