-- The operator identifies the game and payee. Only the chain supplies a payment output.
CREATE TABLE g AS FROM 'history/chain/bch-claims.parquet';
SELECT checked(count(*)=2756803 AND count(DISTINCT(bet_txid,bet_vout))=2756803
 AND count(recorded)=count(*) AND countif(recorded)=count(DISTINCT game_id) FILTER(recorded)
 AND countif(recorded AND (game_id IS NULL OR claimed_total_sats IS NULL OR regular_payout_sats IS NULL
 OR excess_returned_sats IS NULL OR regular_payout_sats<0 OR excess_returned_sats<0
 OR claimed_total_sats<>regular_payout_sats+excess_returned_sats OR claimed_total_sats<0))=0,
 'reported game identities or amounts') FROM g;
SELECT checked(count(*)=2756803 AND countif(settlement_txid IS NOT NULL AND
 (settlement_txid IS DISTINCT FROM spend_hash OR settlement_block_height IS DISTINCT FROM spend_height))=0,
 'deposit keys and earlier spend audit') FROM g JOIN members USING(bet_txid,bet_vout,block_height,sent_sats);
CREATE TABLE reported_names AS
 SELECT player_address,cash_address(player_address) AS cash
 FROM (SELECT DISTINCT player_address FROM g WHERE player_address IS NOT NULL);
CREATE TEMP TABLE source AS
 SELECT g.*,n.cash,m.spend_hash,m.spend_height,m.spend_vin,m.prev_sats,
      a.assigned_inputs,a.origin_transactions,
      coalesce(g.payout_txid_claim,m.spend_hash) AS candidate_txid,
      g.payout_txid_claim IS NOT NULL AND g.payout_txid_claim IS DISTINCT FROM m.spend_hash AS separate_claim
 FROM g JOIN members m USING(bet_txid,bet_vout,block_height,sent_sats)
 LEFT JOIN reported_names n USING(player_address)
 LEFT JOIN multiplicity a ON m.spend_hash=a.spend_hash;

CREATE TABLE claims_by_amount AS
 SELECT candidate_txid,cash,claimed_total_sats,count(*) AS claims_at_amount
 FROM source WHERE recorded AND claimed_total_sats>0 AND candidate_txid IS NOT NULL AND cash IS NOT NULL
 GROUP BY ALL;
CREATE TABLE claims_by_address AS
 SELECT candidate_txid,cash,count(*) AS reported_games,countif(claimed_total_sats>0) AS positive_claims,
     sum(claimed_total_sats) AS sum_claimed
 FROM source WHERE recorded AND candidate_txid IS NOT NULL AND cash IS NOT NULL GROUP BY ALL;

COPY (
 SELECT candidate_txid,count(*) AS claims,sum(claimed_total_sats) AS claimed_sats,min(block_height) AS from_block
 FROM source s ANTI JOIN tx_summary t ON s.candidate_txid=t.spend_hash
 WHERE s.recorded AND s.payout_txid_claim IS NOT NULL AND s.claimed_total_sats>0 GROUP BY ALL
) TO 'history/chain/bch-unseen-claims.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);

CREATE TABLE audit AS
 SELECT s.*,t.spend_height AS candidate_height,t.unreadable,t.total_outputs,
    d.outputs_to_player,d.returned_to_player,d.first_output,
    f.outputs_at_amount,f.unique_output,r.claims_at_amount,b.reported_games,b.positive_claims,b.sum_claimed,
    CASE WHEN NOT s.recorded THEN 'no_validated_game'
      WHEN s.cash IS NULL THEN 'no_usable_payee'
      WHEN s.candidate_txid IS NULL THEN 'no_spend_or_claim'
      WHEN t.spend_hash IS NULL THEN 'claimed_transaction_not_in_extract'
      WHEN t.spend_height<s.block_height THEN 'inconsistent_height'
      WHEN s.claimed_total_sats=0 AND s.payout_txid_claim IS NOT NULL THEN 'zero_with_payment_hash'
      WHEN s.claimed_total_sats=0 AND d.returned_to_player>0 THEN 'zero_with_other_return'
      WHEN s.claimed_total_sats=0 AND t.unreadable>0 THEN 'zero_with_unreadable_outputs'
      WHEN s.claimed_total_sats=0 THEN 'no_positive_player_output'
      WHEN f.outputs_at_amount=1 AND r.claims_at_amount=1 THEN
        if(separate_claim,'unique_separate_output','unique_ordinary_output')
      WHEN d.returned_to_player=b.sum_claimed AND b.positive_claims>1 THEN 'group_total_only'
      WHEN r.claims_at_amount>1 OR f.outputs_at_amount>1 THEN 'nonunique_amount'
      WHEN d.returned_to_player=b.sum_claimed AND d.outputs_to_player>1 THEN 'multiple_outputs_total_only'
      WHEN d.returned_to_player>0 THEN 'different_amount'
      ELSE 'no_matching_player_output' END AS status
 FROM source s LEFT JOIN tx_summary t ON s.candidate_txid=t.spend_hash
 LEFT JOIN by_player d ON d.spend_hash=s.candidate_txid AND d.cash=s.cash
 LEFT JOIN by_amount f ON f.spend_hash=s.candidate_txid AND f.cash=s.cash AND f.paid_sats=s.claimed_total_sats
 LEFT JOIN claims_by_amount r ON r.candidate_txid=s.candidate_txid AND r.cash=s.cash AND r.claimed_total_sats=s.claimed_total_sats
 LEFT JOIN claims_by_address b ON b.candidate_txid=s.candidate_txid AND b.cash=s.cash;
CREATE MACRO unique_match(s) AS s IN ('unique_ordinary_output','unique_separate_output');
SELECT checked(count(*)=2756803 AND count(DISTINCT(bet_txid,bet_vout))=2756803
 AND countif(unique_match(status))=count(DISTINCT(candidate_txid,unique_output)) FILTER(unique_match(status))
 AND countif(unique_match(status) AND (unique_output IS NULL OR NOT recorded OR claims_at_amount<>1
 OR outputs_at_amount<>1 OR claimed_total_sats<=0 OR candidate_height<block_height))=0,
 'individual player outputs must be unique') FROM audit;

COPY (
 SELECT bet_txid,bet_vout,block_height,sent_sats,game_id,recorded,operator_win,played_sats,
        regular_payout_sats,excess_returned_sats,claimed_total_sats,
        spend_hash,spend_vin,spend_height,assigned_inputs,origin_transactions,
        player_address,cash AS player_cashaddr,payout_txid_claim,candidate_txid,candidate_height,
        total_outputs,unreadable,outputs_to_player,returned_to_player,reported_games,positive_claims,sum_claimed,
        outputs_at_amount,claims_at_amount,status,
        CASE WHEN unique_match(status) THEN unique_output END AS paid_vout,
        CASE WHEN unique_match(status) THEN claimed_total_sats END AS matched_sats,
        physical_status AS prior_status
 FROM audit
) TO 'history/chain/bch-payment-proof.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);

COPY (
 SELECT status,recorded,operator_win,count(*) AS deposits,
   count(DISTINCT bet_txid) AS transactions,count(DISTINCT spend_hash) AS spenders,
   sum(sent_sats) AS sent_sats,sum(played_sats) AS played_sats,sum(regular_payout_sats) AS regular_payout_sats,
   sum(excess_returned_sats) AS returned_excess_sats,sum(claimed_total_sats) AS claimed_sats,
   sum(claimed_total_sats) FILTER(unique_match(status)) AS individually_matched_sats,
   countif(assigned_inputs>1) AS multiple_inputs,countif(separate_claim) AS separately_claimed,
   countif(physical_status IS NOT NULL) AS prior_coverage
 FROM audit GROUP BY ALL ORDER BY ALL
) TO 'history/qa/bch-payment-proof.csv' (HEADER);
COPY (
 SELECT physical_status,status,count(*) AS deposits,
        countif(unique_match(status) AND physical_payout_txid IS NOT NULL AND physical_payout_txid=candidate_txid
          AND payout_vout=unique_output AND attributable_sats=claimed_total_sats) AS exact_prior_positive,
        countif(ordinary_match) AS same_spend
 FROM (SELECT *,settlement_txid=spend_hash AS ordinary_match FROM audit WHERE physical_status IS NOT NULL)
 GROUP BY ALL ORDER BY ALL
) TO 'history/qa/bch-proof-overlap.csv' (HEADER);
COPY (
 SELECT candidate_txid,cash,reported_games,positive_claims,sum_claimed,returned_to_player,outputs_to_player,
  countif(separate_claim) AS separately_claimed,countif(NOT separate_claim) AS ordinary_claims,
  countif(unique_match(status)) AS identified_games,
  sum(claimed_total_sats) FILTER(unique_match(status)) AS identified_sats,
  countif(status='zero_with_other_return') AS zero_claims_with_return
 FROM audit WHERE recorded AND cash IS NOT NULL AND candidate_txid IS NOT NULL
  AND reported_games>1 GROUP BY ALL ORDER BY candidate_txid,cash
) TO 'history/qa/bch-player-groups.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
SELECT checked(countif(physical_status='exact_direct')=130 AND
 countif(physical_status='exact_direct' AND status='unique_ordinary_output' AND candidate_txid=physical_payout_txid
   AND unique_output=payout_vout AND attributable_sats=claimed_total_sats)=130 AND
 countif(physical_status='confirmed_ordinary_zero_return' AND status='no_positive_player_output')=178 AND
 countif(physical_status='review_zero_claim_and_return' AND status='zero_with_other_return')=38,
 'recheck the matched 346 tail cases') FROM audit;
