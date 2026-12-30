CREATE TEMP TABLE lookup AS
 SELECT q.bet_txid,q.bet_vout,q.address,q.sent,c.chain_id_num,c.bet_height,c.bet_time
 FROM 'history/qa/archive-keys.parquet' q JOIN raw c USING(bet_txid,bet_vout);
-- The source is in the original numeric namespace. Require agreement on
-- block height, timestamp, output index, address and value as well as ID.
CREATE TEMP TABLE match_log AS
 WITH rows AS (
  SELECT split_part(header_data,',',3)::BIGINT AS raw_id,header_data,vouts
  FROM read_csv('../../filteredDice.txt',delim=':',header=false,quote='',escape='',auto_detect=false,
   columns={'header_data':'VARCHAR','vins':'VARCHAR','vouts':'VARCHAR'})
 )
 SELECT l.bet_txid,l.bet_vout,r.raw_id,
  split_part(r.header_data,',',2)::INTEGER=l.bet_height AS height_agrees,
  split_part(r.header_data,',',1)::BIGINT=l.bet_time AS time_agrees,
  split_part(split_part(r.vouts,';',l.bet_vout+1),',',1)=l.address AS address_agrees,
  split_part(split_part(r.vouts,';',l.bet_vout+1),',',2)::BIGINT=l.sent AS stake_agrees
 FROM rows r JOIN lookup l ON l.chain_id_num=r.raw_id;
COPY (FROM match_log) TO 'history/qa/archive-filtered.parquet' (FORMAT PARQUET);
