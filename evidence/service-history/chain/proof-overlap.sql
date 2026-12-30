-- An amount can have a unique match even if other claims to the payee remain unpaid.
-- Keep the output-level match and these additional sources of uncertainty in separate fields.
CREATE TEMP VIEW reserved AS FROM 'history/chain/bch-tail-reserved.parquet';
CREATE TEMP VIEW other_keys AS FROM 'history/chain/bch-single-overlap.parquet';
CREATE TEMP TABLE per_address AS
 SELECT candidate_txid,cash,countif(unique_match(status)) AS individually_identified,
    countif(claimed_total_sats>0) AS stated_positive,
    sum(claimed_total_sats) AS stated_total,max(returned_to_player) AS physical_total
 FROM audit WHERE recorded AND cash IS NOT NULL AND candidate_txid IS NOT NULL GROUP BY ALL;
-- A separate claim cannot make an unverified deposit disappear from its actual spender.
CREATE TEMP TABLE per_transaction AS
 WITH membership AS (
  SELECT candidate_txid,recorded,claimed_total_sats,cash FROM audit WHERE candidate_txid IS NOT NULL
  UNION ALL
  SELECT spend_hash,recorded,claimed_total_sats,cash FROM audit
   WHERE spend_hash IS NOT NULL AND spend_hash IS DISTINCT FROM candidate_txid
 )
 SELECT candidate_txid,countif(recorded AND claimed_total_sats>0 AND cash IS NULL) AS unnamed_positive,
        countif(NOT recorded) AS unvalidated_members
 FROM membership GROUP BY ALL;
CREATE TEMP TABLE unknown_amounts AS SELECT spend_hash,paid_sats,count(*) AS unknown_outputs
 FROM physical WHERE cash IS NULL AND paid_sats>0 GROUP BY ALL;
CREATE TEMP TABLE scrutiny AS
 SELECT a.bet_txid,a.bet_vout,a.game_id,a.status,a.candidate_txid,a.unique_output AS payment_vout,
      a.claimed_total_sats,a.cash,a.reported_games,a.positive_claims,a.assigned_inputs,
      addr.individually_identified,addr.stated_total,addr.physical_total,
      a.unreadable AS unreadable_positive,
      addr.stated_total=addr.physical_total AND addr.individually_identified=addr.stated_positive
        AND a.unreadable=0 AS complete_address,
      coalesce(t.unnamed_positive,0) AS unnamed_positive,coalesce(t.unvalidated_members,0) AS unvalidated_members,
      coalesce(r.single_keys,0) AS single_keys,coalesce(n.unknown_outputs,0) AS unreadable_same_amount,
      z.h IS NOT NULL AND (z.bet_txid,z.bet_vout)<>(a.bet_txid,a.bet_vout) AS other_tail_key,
      a.physical_status='exact_direct' AND a.physical_payout_txid=a.candidate_txid
        AND a.payout_vout=a.unique_output AS earlier_verified,
      CASE WHEN other_tail_key THEN 'claimed_elsewhere'
           WHEN single_keys>0 THEN 'overlaps_single_transaction'
           WHEN unnamed_positive>0 OR unreadable_positive>0 THEN 'unknown_payee'
           WHEN NOT complete_address THEN 'incomplete_player_total'
           WHEN unvalidated_members>0 THEN 'shares_with_unverified_games'
           ELSE 'individually_reconciled' END AS overlap_check
 FROM audit a JOIN per_address addr USING(candidate_txid,cash) JOIN per_transaction t USING(candidate_txid)
 LEFT JOIN other_keys r ON r.h=a.candidate_txid
 LEFT JOIN reserved z ON z.h=a.candidate_txid AND z.vout=a.unique_output
 LEFT JOIN unknown_amounts n ON n.spend_hash=a.candidate_txid AND n.paid_sats=a.claimed_total_sats
 WHERE unique_match(a.status);
SELECT checked(count(*)=(SELECT count(*) FROM audit WHERE unique_match(status)) AND
 count(*)=count(DISTINCT(candidate_txid,payment_vout)) AND countif(earlier_verified)=130
 AND countif(stated_total IS NULL OR physical_total IS NULL OR complete_address IS NULL)=0,
 'additional overlap checks') FROM scrutiny;
COPY (FROM scrutiny) TO 'history/chain/bch-output-claims.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
COPY (
 SELECT status,overlap_check,count(*) AS deposits,
  sum(claimed_total_sats) AS claimed_sats,countif(earlier_verified) AS earlier_verified,
  countif(single_keys>0) AS shares_single,countif(other_tail_key) AS reused_reserved_outpoint,
  countif(unvalidated_members>0) AS shares_unverified,countif(unnamed_positive>0) AS unnamed_positive,
  countif(unreadable_same_amount>0) AS obscured,countif(unreadable_positive>0) AS any_obscured,
  countif(NOT complete_address) AS insufficient_group_evidence
 FROM scrutiny GROUP BY ALL ORDER BY ALL
) TO 'history/qa/bch-claim-overlap.csv' (HEADER);
