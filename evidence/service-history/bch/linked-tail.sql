-- The earlier tail audit located spends from transaction inputs. Exact payments
-- additionally required a unique output matching the reported script and amount.
CREATE TEMP TABLE tail AS
 SELECT p.*,g.game_id,g.player_script,count(*) OVER(PARTITION BY p.bet_txid) AS target_outputs
 FROM '../bch-refresh-980113/rules/game-api/game-payout-outpoints.parquet' p
 JOIN '../bch-refresh-980113/rules/game-api/game-outpoints.parquet' g
 USING(bet_txid,bet_vout,base58_address,block_height,stake_sats)
 WHERE row(p.observation_status,p.operator_win,p.operator_payout_sats,p.operator_refund_sats,p.payout_txid_claim)
 IS NOT DISTINCT FROM row(g.observation_status,g.operator_win,g.operator_payout_sats,g.operator_refund_sats,g.payout_txid_claim);

SELECT checked(count(*)=17651 AND count(DISTINCT (bet_txid,bet_vout))=17651
 AND count(physical_payout_txid)=count(DISTINCT (physical_payout_txid,payout_vout))
    FILTER(physical_payout_txid IS NOT NULL),'BCH tail audit identity and payout uniqueness') FROM tail;

-- A spending transaction can cover several deposits to the same player.
-- Keep the key of the game that owns the payment, never a repeated amount.
CREATE TEMP TABLE physical AS
 SELECT p.bet_txid,p.bet_vout,p.target_outputs,p.base58_address,p.block_height,p.stake_sats,p.game_id,
 p.ordinary_txid,p.ordinary_block,p.resolution_status,p.physical_payout_txid,p.payout_vout,
 p.player_script,p.matched_outputs,p.claims_to_matched_output,p.ordinary_player_output_sats,
 p.operator_payout_sats,p.operator_refund_sats,p.operator_win,
 CASE p.resolution_status WHEN 'exact_direct' THEN p.matched_amount_sats
      WHEN 'confirmed_ordinary_zero_return' THEN 0 END AS attributable_sats,
 other.bet_txid AS paid_bet_txid,other.bet_vout AS paid_bet_vout
 FROM tail p LEFT JOIN tail other
 ON p.resolution_status='review_zero_claim_and_return' AND other.resolution_status='exact_direct'
 AND other.ordinary_txid=p.ordinary_txid AND other.player_script=p.player_script
 AND other.matched_amount_sats=p.ordinary_player_output_sats
 WHERE p.target_outputs>1;

SELECT checked(count(*)=346 AND count(DISTINCT (bet_txid,bet_vout))=346 AND count(DISTINCT bet_txid)=43
 AND count(ordinary_txid)=346 AND count(player_script)=346 AND countif(ordinary_block BETWEEN block_height AND 980113)=346
 AND countif(resolution_status='exact_direct' AND matched_outputs=1 AND claims_to_matched_output=1
   AND physical_payout_txid=ordinary_txid AND payout_vout IS NOT NULL
   AND attributable_sats=ordinary_player_output_sats AND attributable_sats=operator_payout_sats+operator_refund_sats)=130
 AND countif(resolution_status='confirmed_ordinary_zero_return' AND ordinary_player_output_sats=0
   AND attributable_sats=0 AND NOT operator_win AND operator_payout_sats+operator_refund_sats=0)=178
 AND countif(resolution_status='review_zero_claim_and_return' AND paid_bet_txid IS NOT NULL
   AND ordinary_player_output_sats>0 AND attributable_sats IS NULL AND NOT operator_win)=38
 AND sum(attributable_sats)=16306238989,'BCH multi-target physical evidence') FROM physical;

SELECT checked(count(*)=346 AND countif(c.game_status='recorded' AND p.game_id=c.game_id
 AND p.operator_win=c.operator_win AND p.operator_payout_sats=c.regular_payout_sats
 AND p.operator_refund_sats=c.refund_sats)=346,'Prior game records differ from the BCH tail')
 FROM physical p JOIN cached c USING(bet_txid,bet_vout);
