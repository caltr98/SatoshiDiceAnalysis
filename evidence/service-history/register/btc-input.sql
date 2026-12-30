-- Separate measurements from the inferred clock and from the HMAC result.
SET threads=4;
SET memory_limit='4GiB';
CREATE VIEW transfers AS FROM 'history/chain/single.parquet';
CREATE VIEW original AS FROM 'history/payouts/matches.parquet';
CREATE VIEW references_btc AS FROM 'history/protocol/rolls.parquet';
CREATE TEMP TABLE extra AS
 SELECT bet_txid,bet_vout,alt_wf,alt_wn,alt_wc,alt_wg
 FROM 'history/payouts/alternative.parquet' WHERE alt_wf OR alt_wn OR alt_wc OR alt_wg;

-- The H11 loss formula coincides exactly with BTC-4, BTC-5, BTC-6.
-- Keep the previous BTC-3 mask in the original comparison.
CREATE MACRO replace_third(mask,matched) AS
    ((mask & 1019) | CASE WHEN matched THEN 4 ELSE 0 END)::USMALLINT;
CREATE MACRO signed_fee_mask(mask) AS replace_third(mask,(mask&56)<>0);
CREATE VIEW money AS
 SELECT m.bet_txid,m.bet_vout,m.threshold::INTEGER AS threshold,m.dice_address,
        m.block_height,m.bet_date,m.period,m.discovery,
        m.stake_sats,m.payout_sats,m.recipient_outputs,m.old_win,m.original,
        m.refund,m.wb,m.wg AS previous_wins,m.ld AS previous_losses,
        replace_third(m.wb,m.payout_sats+50000 >= CASE WHEN m.threshold=1 THEN 64000*m.stake_sats
                                   ELSE (980::BIGINT*65536*m.stake_sats)//(1000*m.threshold) END) AS lower_bits,
        replace_third(m.wf,z.alt_wf) AS integer_wins,
        replace_third(m.wn,z.alt_wn) AS nearest_wins,
        replace_third(m.wc,z.alt_wc) AS ceiling_wins,
        replace_third(m.wa,z.alt_wg) AS simple_wins,
        replace_third(m.wg,z.alt_wg) AS expanded_wins,
        signed_fee_mask(m.lf) AS integer_losses,signed_fee_mask(m.ld) AS truncated_losses,
        signed_fee_mask(m.ln) AS nearest_losses,signed_fee_mask(m.lc) AS ceiling_losses
 FROM original m LEFT JOIN extra z USING(bet_txid,bet_vout);
CREATE VIEW recipients AS
 SELECT bet_txid,bet_vout,spend_height,spend_date,recipient_evidence,inventory,
        addressed_sats,first_sats,first_n,any_sats,any_n,marker_count,marker_sats,
        identity_agrees,spend_agrees,target_vins,chain_date,bet_height,archive_fee,spend_fee
 FROM transfers WHERE eligibility='eligible';
