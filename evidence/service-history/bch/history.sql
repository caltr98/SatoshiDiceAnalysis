-- Aggregate settlement amounts appear once in the batch report. On an individual
-- row show a return only if one game owns it or a separate payment was verified.
CREATE VIEW singles AS
 SELECT d.bet_txid,d.bet_vout,d.block_height,d.target_canonical_base58 AS address,d.stake_sats AS sent_sats,
 d.target_outputs,d.disposition,c.bet_date AS block_time,d.settlement_block_height,
 c.payout_txid AS settlement_txid,c.same_actor_settlement_bets AS batch_size,
 CASE WHEN c.same_actor_settlement_bets=1 AND c.spender_count=1 THEN c.payout_sats END AS direct_sats,
 s.payout_txid AS separate_txid,s.payout_sats AS separate_sats,s.payout_block AS separate_height,
 d.new_win::BOOLEAN AS ledger_win,l.outcome_resolution_status,l.rule_resolution_status AS ledger_rule,
 l.multiplier_decimal::DECIMAL(18,2) AS ledger_multiplier
 FROM deposits d JOIN candidates c USING(bet_txid,bet_vout,block_height,stake_sats)
 LEFT JOIN ledger l ON l.bet_txid=c.bet_txid AND l.bet_vout=c.bet_vout AND l.dice_address=c.dice_address
 LEFT JOIN separate s ON s.event_id=c.event_id AND s.bet_txid=c.bet_txid
 WHERE d.target_outputs=1 AND c.dice_address=d.target_canonical_base58;
CREATE VIEW multiple AS
 SELECT d.bet_txid,d.bet_vout,d.block_height,d.target_canonical_base58 AS address,d.stake_sats AS sent_sats,
 d.target_outputs,d.disposition,a.block_timestamp AS block_time
 FROM deposits d JOIN actors a USING(bet_txid,bet_vout,block_height,target_canonical_base58,stake_sats)
 WHERE d.target_outputs>1;
CREATE VIEW funding AS FROM singles UNION ALL BY NAME FROM multiple;

CREATE VIEW assigned AS
 SELECT f.*,CASE WHEN b.event_id IS NULL THEN coalesce(o.regime,e.regime) END AS regime,
 CASE WHEN b.event_id IS NULL THEN coalesce(o.roll_threshold,e.roll_threshold) END AS rule_threshold,
 coalesce(o.multiplier_decimal,e.multiplier_decimal)::DECIMAL(18,2) AS multiplier,
 CASE WHEN b.event_id IS NOT NULL THEN 'bounded_rule_interval'
      WHEN o.event_id IS NOT NULL THEN 'exact_event_override'
      WHEN e.regime IS NOT NULL THEN 'exact_height_epoch' ELSE 'unknown' END AS rule_status,
 b.candidate_regimes,b.candidate_thresholds,o.address_rule_match,o.game_id AS override_id
 -- Both menus operated in block 578470. Its events have overrides and no height epoch.
 FROM funding f LEFT JOIN epochs e ON f.address=e.address AND f.block_height>=e.valid_from_height
 AND (e.valid_to_height IS NULL OR f.block_height<e.valid_to_height)
 LEFT JOIN overrides o ON f.target_outputs=1 AND o.bet_txid=f.bet_txid AND o.dice_address=f.address
 LEFT JOIN bounded b ON f.target_outputs=1 AND b.bet_txid=f.bet_txid AND b.dice_address=f.address;

CREATE VIEW compared AS
 SELECT f.*,g.* EXCLUDE(bet_txid,bet_vout,played_sats,timestamp_ms),
 g.played_sats AS reported_bet_sats,epoch_ms(g.timestamp_ms) AS game_time,
 a.prize_txid,a.prize_sats,a.prize_height,
 CASE WHEN g.game_id=946144 THEN (SELECT txid FROM reimbursement) END AS reimbursement_txid,
 NULL::BIGINT AS reimbursement_sats,
 CASE WHEN g.source_set IS NULL THEN
        CASE WHEN r.empty_response THEN 'empty_response' WHEN r.returned THEN 'missing_index'
             WHEN r.returned=false THEN 'request_failed' ELSE 'no_cached_game' END
      WHEN g.conflict OR g.duplicate_id THEN 'conflict'
      WHEN g.operator_error IS NOT NULL THEN 'reported_error'
      WHEN g.game_id IS NULL OR g.operator_threshold IS NULL OR g.roll IS NULL OR g.roll NOT BETWEEN 0 AND 65535
        OR g.operator_win IS DISTINCT FROM (g.roll<g.operator_threshold) THEN 'invalid_outcome'
      WHEN g.played_sats IS NULL OR g.played_sats<=0 OR g.played_sats>f.sent_sats
        OR g.regular_payout_sats IS NULL OR g.regular_payout_sats<0
        OR g.refund_sats<0 OR g.refund_sats>f.sent_sats-g.played_sats
        OR (g.overmax IS NOT NULL AND g.overmax<>(g.played_sats<f.sent_sats)) THEN 'amount_conflict'
      ELSE 'recorded' END AS game_status,
 g.operator_threshold=f.rule_threshold AS threshold_matches,
 g.operator_win=f.ledger_win AS outcome_matches,
 g.payout_txid_claim=coalesce(f.separate_txid,f.settlement_txid) AS claim_matches_txid
 FROM assigned f LEFT JOIN games g USING(bet_txid,bet_vout)
 LEFT JOIN request_state r USING(bet_txid) LEFT JOIN awards a USING(game_id);

CREATE VIEW transfers AS
 SELECT *,CASE WHEN game_status='recorded' THEN reported_bet_sats END AS played_sats,
 sent_sats-played_sats AS excess_sats,
 CASE WHEN excess_sats=0 THEN 0 ELSE excess_sats-refund_sats END AS unreturned_excess_sats,
 CASE WHEN game_status='recorded' THEN regular_payout_sats+
      CASE WHEN excess_sats=0 THEN 0 ELSE refund_sats END END AS claimed_total_sats,
 coalesce(separate_sats,direct_sats) AS attributable_sats,
 CASE WHEN game_status='recorded' THEN operator_win ELSE ledger_win END AS comparison_win,
 CASE WHEN game_status='recorded' THEN played_sats WHEN source_set IS NULL THEN sent_sats END AS comparison_stake,
 CASE WHEN game_status='recorded' THEN regular_payout_sats WHEN source_set IS NULL THEN attributable_sats END AS comparison_paid,
 CASE WHEN game_status='recorded' THEN 'operator'
      WHEN source_set IS NULL AND ledger_win IS NOT NULL AND attributable_sats IS NOT NULL THEN 'gross_transfer' END AS comparison_source
 FROM compared;
CREATE VIEW predicted AS
 SELECT *, CASE WHEN comparison_source IS NOT NULL THEN
   CASE WHEN comparison_win THEN comparison_stake::HUGEINT*(multiplier*100)::HUGEINT ELSE 0 END END AS hundredths,
 CASE WHEN comparison_source IS NOT NULL THEN
   CASE WHEN comparison_win THEN trunc(comparison_stake::DOUBLE*multiplier::DOUBLE)::BIGINT ELSE 0 END END AS binary_truncated_sats
 FROM transfers;
CREATE VIEW prepared AS SELECT * EXCLUDE(hundredths,comparison_paid,comparison_stake),
 (hundredths//100)::BIGINT AS predicted_floor_sats,
 comparison_paid-(hundredths//100)::BIGINT AS floor_residual_sats,
 comparison_paid=(hundredths+50)//100 AS nearest_matches,
 comparison_paid=(hundredths+99)//100 AS ceiling_matches,
 comparison_paid=binary_truncated_sats AS binary_matches,
 claimed_total_sats=attributable_sats AS claim_matches_return
 FROM predicted;

-- Push the height filter into the Parquet scans before joining the funding sources.
CREATE MACRO mixed_height() AS 578470;
SELECT checked(count(*)=1 AND min(last_old_block_height)=mixed_height(),'Mixed height')
 FROM transitions WHERE first_new_block_height=last_old_block_height;
CREATE VIEW address_rows AS FROM prepared WHERE block_height<>mixed_height();
CREATE VIEW mixed_rows AS FROM prepared WHERE block_height=mixed_height();
