-- Compare keys before allowing an archival payment to borrow a mined timestamp.
COPY (
 SELECT coalesce(c.bet_txid,p.bet_txid) AS bet_txid,coalesce(c.bet_vout,p.bet_vout) AS bet_vout,
  c.* EXCLUDE(bet_txid,bet_vout,spend_outputs,bet_time,spend_time),
  p.period,p.eligibility,p.disposition,p.payout_sats,p.funding_return_sats,p.recipient_outputs,
  p.old_win,p.old_exclusion,p.separate_candidates,p.principal_candidates,p.possible_separate_txids,
  p.block_height AS archive_height,p.bet_date AS archive_date,p.payout_txid AS archive_spend,
  p.stake_sats AS archive_stake,p.dice_address AS archive_address,p.miner_fee_sats AS archive_fee,
  p.settlement_height AS archive_spend_height,p.target_inputs AS archive_target_inputs,
  CASE WHEN p.bet_txid IS NULL THEN 'chain_only'
       WHEN c.bet_txid IS NULL THEN 'archive_only'
       ELSE 'both' END AS inventory,
  CASE WHEN p.bet_txid IS NOT NULL AND c.bet_txid IS NOT NULL THEN
        p.stake_sats=c.sent AND p.dice_address=c.address AND p.threshold=c.threshold END AS identity_agrees,
  CASE WHEN p.bet_txid IS NOT NULL AND c.bet_txid IS NOT NULL THEN
        p.payout_txid IS NOT DISTINCT FROM c.spend_hash END AS spend_agrees
 FROM (FROM with_groups WHERE n_target=1) c FULL JOIN previous p USING(bet_txid,bet_vout)
) TO 'history/chain/single.parquet' (FORMAT PARQUET);
