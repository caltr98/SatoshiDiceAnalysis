COPY (
 SELECT hash,block_number,block_timestamp,filename,
    list_transform(inputs, i -> struct_pack(vin:=i.index,prev:=i.spent_transaction_hash,
                   vout:=i.spent_output_index,owners:=i.addresses)) AS sources,
    list_transform(outputs, o -> struct_pack(vout:=o.index,recipients:=o.addresses,sats:=o.value::BIGINT)) AS paid
 FROM read_parquet('../../../../incoming/bigquery/bch_transactions_478559_845676-*.parquet',filename=true) e
 SEMI JOIN requested h USING(hash)
) TO 'history/chain/cash-transfers.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
