-- The server already has the 4,828,612 comparison records.
COPY (
 SELECT bet_txid,bet_vout,eligibility,original,old_win,dice_address AS address,
        stake_sats AS sent,block_height,swept
 FROM 'outcomes.parquet' WHERE eligibility<>'eligible' ORDER BY bet_txid,bet_vout
) TO 'history/chain/other-original.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
SELECT CASE WHEN count(*)=1953 AND count(old_win)=307 AND countif(swept AND old_win=0)=169
 THEN true ELSE error('noncomparison population') END FROM 'history/chain/other-original.parquet';
