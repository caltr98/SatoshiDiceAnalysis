CREATE TEMP TABLE linked AS
 SELECT DISTINCT x.id FROM matched_transaction x
 JOIN '../previous/audit/history/chain/raw.parquet' c
 ON c.chain_id_num=x.txkey AND x.bet_vout=c.bet_vout
 WHERE try_cast(split_part(list_extract(string_split(c.spend_outputs,';'),x.vout+1),',',1) AS BIGINT)=c.requested_id;
