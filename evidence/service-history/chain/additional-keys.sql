COPY (
 SELECT chain_id_num,bet_txid,bet_vout,bet_height,sent,address,spend_hash,payout_sats AS archive_payout,
   CASE WHEN inventory='chain_only' THEN 'absent_from_archive'
        WHEN eligibility='no_identified_return' THEN 'no_attributed_return'
        WHEN eligibility='eligible' AND recipient_outputs=2 THEN 'two_recipient_outputs' END AS cohort
 FROM 'history/chain/single.parquet'
 WHERE inventory='chain_only' OR eligibility='no_identified_return'
 OR (eligibility='eligible' AND recipient_outputs=2)
) TO 'history/chain/additional-keys.parquet' (FORMAT PARQUET);
SELECT checked(count(*)=93918 AND count(DISTINCT (bet_txid,bet_vout))=93918
 AND countif(cohort='absent_from_archive')=93761 AND countif(cohort='no_attributed_return')=139
 AND countif(cohort='two_recipient_outputs')=18,'additional single-target populations')
 FROM 'history/chain/additional-keys.parquet';
