COPY (
 SELECT m.*,s.spend_height,s.spend_date,s.recipient_evidence,s.addressed_sats,
        s.first_sats,s.first_n,s.any_sats,s.any_n,s.marker_count,s.marker_sats,
        s.identity_agrees,s.spend_agrees,s.target_vins,
        m.bet_date=s.chain_date AS date_equal,m.block_height=s.bet_height AS height_equal,
        s.spend_fee,s.archive_fee,
        s.inventory='both' AND s.identity_agrees AND s.spend_agrees AND s.target_vins=1
           AND m.recipient_outputs=1 AND (s.addressed_sats IS NULL OR s.addressed_sats=m.payout_sats)
           AS consistent_recipient
 FROM money m LEFT JOIN recipients s USING(bet_txid,bet_vout)
) TO 'history/register/btc-payments.parquet' (FORMAT PARQUET);
