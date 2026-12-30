-- Numeric values are native satoshis. Empty spend fields represent unspent outputs.
COPY (
 SELECT *, to_timestamp(bet_time)::TIMESTAMP AS chain_date,
        to_timestamp(spend_time)::TIMESTAMP AS spend_date,
        right(bet_txid,1) IN ('0','2','4','6','8','a','c','e') AS discovery,
        CASE WHEN marker_count=0 THEN first_id WHEN marker_count=1 THEN marker_id END AS requested_id,
        CASE WHEN marker_count=0 THEN first_n WHEN marker_count=1 THEN marker_n END AS requested_n,
        CASE WHEN marker_count=0 THEN first_sats WHEN marker_count=1 THEN marker_sats END AS requested_total
 FROM read_csv('history/chain/chain.tsv.gz', delim='\t',header=true,auto_detect=false,
    compression='gzip',quote='',escape='',columns={
    'bet_txid':'VARCHAR','bet_vout':'INTEGER','chain_id_num':'BIGINT','bet_time':'BIGINT','bet_height':'INTEGER',
    'address':'VARCHAR','sent':'BIGINT','n_target':'INTEGER','n_funding':'INTEGER','first_id':'BIGINT',
    'marker_count':'INTEGER','marker_ids':'INTEGER','marker_id':'BIGINT','spend_hash':'VARCHAR',
    'spend_id':'BIGINT','spend_time':'BIGINT','spend_height':'INTEGER','spend_fee':'BIGINT',
    'target_vins':'INTEGER','spend_vins':'INTEGER','spend_vouts':'INTEGER','first_n':'INTEGER',
    'first_sats':'BIGINT','any_n':'INTEGER','any_sats':'BIGINT','marker_n':'INTEGER',
    'marker_sats':'BIGINT','spend_outputs':'VARCHAR'})
) TO 'history/chain/raw.parquet' (FORMAT PARQUET);
