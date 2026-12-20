COPY (
 SELECT m.*,r.independent_win,r.hash_only_win,r.indexed_win,r.roll_status,r.protocol,
        CASE WHEN NOT coalesce(consistent_recipient,false) THEN 'recipient_review'
             WHEN refund<>0 AND (expanded_wins|truncated_losses)<>0 THEN 'ambiguous'
             WHEN refund<>0 THEN 'refund_like'
             WHEN expanded_wins<>0 AND truncated_losses<>0 THEN 'ambiguous'
             WHEN expanded_wins<>0 THEN 'win_match'
             WHEN truncated_losses<>0 THEN 'loss_match'
             ELSE 'unexplained' END AS payment_class,
        CASE payment_class WHEN 'win_match' THEN true WHEN 'loss_match' THEN false END AS payment_win,
        CASE WHEN payment_class='win_match' AND (bit_count(expanded_wins)=1 OR expanded_wins=448)
             THEN expanded_wins END AS win_signal,
        -- Minimum 1 denotes direct evidence below both later floors, without a deduction.
        CASE WHEN payment_class='loss_match' THEN
            CASE WHEN truncated_losses=66 AND payout_sats<5430 THEN 1
                 WHEN truncated_losses=128 AND payout_sats=5430 THEN 5430
                 WHEN truncated_losses=768 AND payout_sats=5460 THEN 5460 END END AS floor_signal
 FROM 'history/register/btc-payments.parquet' m
 JOIN references_btc r USING(bet_txid,bet_vout)
 WHERE r.eligibility='eligible' AND r.threshold=m.threshold AND r.dice_address=m.dice_address
  AND r.bet_date=m.bet_date AND r.split=if(m.discovery,'even','odd')
) TO 'history/register/btc-evidence.parquet' (FORMAT PARQUET);
