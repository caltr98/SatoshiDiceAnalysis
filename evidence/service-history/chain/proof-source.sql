-- Export only reported game components and the prior tail checks after the full linked audit.
COPY (
 SELECT bet_txid,bet_vout,block_height,sent_sats,linked_class,recorded,game_id,
     operator_win,reported_bet_sats,played_sats,regular_payout_sats,excess_returned_sats,claimed_total_sats,
     player_address,payout_txid_claim,settlement_txid,settlement_block_height,physical_status,
     physical_payout_txid,payout_vout,attributable_sats
 FROM 'history/bch/linked-outpoints.parquet' WHERE target_outputs>1
) TO 'history/chain/bch-claims.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
SELECT CASE WHEN count(*)=2756803 AND count(DISTINCT bet_txid)=55120 AND sum(sent_sats)=1869741151540
 AND count(physical_status)=346 AND count(attributable_sats)=308 AND countif(recorded AND claimed_total_sats IS NULL)=0
 THEN true ELSE error('multi-output game projection') END FROM 'history/chain/bch-claims.parquet';
