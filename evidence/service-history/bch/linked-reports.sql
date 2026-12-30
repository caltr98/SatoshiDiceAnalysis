CREATE VIEW data AS SELECT *, if(target_outputs>1,'multiple','single') AS population
 FROM 'history/bch/linked-outpoints.parquet';

SELECT checked(count(*)=4504944 AND sum(sent_sats)=25933848013673 AND countif(cached_status='recorded')=24860
 AND countif(ledger_win IS NOT NULL)=1743861 AND countif(cached_status IS NULL OR recorded IS NULL)=0
 AND countif(rule_status='exact_event_override')=912 AND countif(rule_status='bounded_rule_interval')=2
 AND countif(target_outputs>1 AND ledger_win IS NOT NULL)=0
 AND countif(target_outputs>1 AND cached_status='recorded')=409
 AND countif(linked_processed)=(SELECT processed FROM totals),'BCH combined coverage') FROM data;

SELECT checked(count(*)=1748141 AND count(DISTINCT (bet_txid,bet_vout))=1748141
 AND count(linked_processed)=0,'Single-target keys') FROM data WHERE target_outputs=1;
SELECT checked(count(*)=2756803 AND count(DISTINCT (batch_id,bet_vout))=2756803
 AND count(linked_processed)=2756803 AND count(settlement_txid)=346 AND count(physical_status)=346
 AND count(physical_payout_txid)=130 AND count(attributable_sats)=308 AND sum(attributable_sats)=16306238989
 AND countif(physical_status='review_zero_claim_and_return' AND paid_bet_txid IS NOT NULL
     AND attributable_sats IS NULL)=38,'Multiple-target keys and physical links')
 FROM data JOIN batches USING(bet_txid) WHERE data.target_outputs>1;

SELECT checked(count(*)=count(DISTINCT game_id) AND countif((played_sats>0 AND sent_sats=played_sats+excess_sats
 AND excess_sats=excess_returned_sats+unreturned_at_play_sats AND unreturned_at_play_sats>=0
 AND claimed_total_sats=regular_payout_sats+excess_returned_sats AND excess_returned_sats>=0
 AND operator_win=(roll<operator_threshold) AND roll BETWEEN 0 AND 65535
 AND operator_threshold=rule_threshold AND floor_residual_sats IS NOT NULL) IS NOT TRUE)=0
 AND countif(linked_processed AND standard_payout_sats IS DISTINCT FROM predicted_floor_sats)=0,
 'BCH unique games, stake conservation, rolls and arithmetic') FROM data WHERE recorded;
SELECT checked(count(played_sats)=0 AND count(claimed_total_sats)=0 AND count(unreturned_at_play_sats)=0,
 'Unresolved reports contributed to played amounts') FROM data WHERE NOT recorded;
SELECT checked(count(prize_txid)=11 AND sum(prize_sats)=22000000 AND countif(prize_txid=settlement_txid)=0
 AND countif(game_id=946144 AND sent_sats=3448799768 AND played_sats=750000000
 AND unreturned_at_play_sats=2698799768 AND reimbursement_sats=2698000000
 AND remaining_after_reimbursement_sats=799768)=1
 AND countif(game_id=982652 AND claimed_total_sats=2375000000 AND excess_returned_sats=1250000000
 AND regular_payout_sats=1125000000 AND claim_matches_return)=1,'Reimbursement, refund and prize separation')
 FROM data;

COPY (SELECT coalesce(population,'all') AS population,count(*) AS outpoints,sum(sent_sats) AS sent_sats,
 count(*) FILTER(cached_status='recorded') AS prior_games,count(*) FILTER(linked_processed) AS linked_processed,
 count(*) FILTER(evidence_status='both') AS overlaps,count(*) FILTER(evidence_status='linked_only') AS additional,
 count(*) FILTER(evidence_status='cache_only') AS cache_only,count(*) FILTER(evidence_status='conflict') AS conflicts,
 count(*) FILTER(recorded) AS recorded,count(*) FILTER(recorded AND operator_win) AS wins,
 count(*) FILTER(recorded AND NOT operator_win) AS losses,count(*) FILTER(NOT recorded) AS other_outputs,
 sum(played_sats) AS played_sats,sum(regular_payout_sats) AS reported_regular_sats,
 sum(excess_sats) AS excess_sats,sum(excess_returned_sats) AS excess_returned_sats,
 sum(unreturned_at_play_sats) AS unreturned_at_play_sats,sum(reimbursement_sats) AS later_reimbursement_sats,
 sum(prize_sats) AS verified_prize_sats,count(claim_matches_return) AS individually_comparable,
 count(*) FILTER(claim_matches_return=false) AS amount_discrepancies,
 count(*) FILTER(floor_residual_sats<>0) AS payout_discrepancies
 FROM data GROUP BY GROUPING SETS ((),(population)) ORDER BY 1)
 TO 'history/bch/linked-totals.csv' (HEADER);

COPY (SELECT population,cached_status,linked_source,api_status,linked_class,evidence_status,
 count(*) AS outpoints,count(*) FILTER(api_matches>1) AS repeated_indices,
 count(*) FILTER(reused_across_sources) AS reused_across_sources,count(*) FILTER(cache_conflict) AS cache_conflicts,
 count(*) FILTER(recorded) AS recorded,count(*) FILTER(NOT recorded AND reported_gap_sats>0) AS unresolved_positive_gaps,
 count(*) FILTER(excess_sats>0) AS positive_excess,count(*) FILTER(unreturned_at_play_sats>0) AS excess_not_returned,
 sum(sent_sats) AS sent_sats,sum(played_sats) AS played_sats,sum(regular_payout_sats) AS reported_regular_sats,
 sum(excess_returned_sats) AS excess_returned_sats,sum(unreturned_at_play_sats) AS unreturned_at_play_sats
 FROM data GROUP BY ALL ORDER BY ALL) TO 'history/bch/linked-coverage.csv' (HEADER);

COPY (SELECT population,regime,address,rule_threshold,multiplier,operator_win,count(*) AS recorded,
 count(*) FILTER(floor_residual_sats=0) AS floor_matches,count(*) FILTER(nearest_matches) AS nearest_matches,
 count(*) FILTER(ceiling_matches) AS ceiling_matches,count(*) FILTER(binary_matches) AS binary_matches,
 count(*) FILTER(floor_residual_sats<>0 AND NOT (nearest_matches OR ceiling_matches OR binary_matches)) AS unexplained,
 min(floor_residual_sats) AS least_residual,max(floor_residual_sats) AS greatest_residual
 FROM data WHERE recorded GROUP BY ALL ORDER BY ALL) TO 'history/bch/linked-payouts.csv' (HEADER);

COPY (SELECT physical_status,count(*) AS outpoints,count(DISTINCT bet_txid) AS deposits,
 count(DISTINCT settlement_txid) AS spends,count(physical_payout_txid) AS matched_outputs,
 count(paid_bet_txid) AS linked_to_another_game,count(attributable_sats) AS attributed,
 sum(attributable_sats) AS attributed_sats,count(claim_matches_return) AS comparable,
 count(*) FILTER(claim_matches_return=false) AS amount_discrepancies,
 count(*) FILTER(game_id IS DISTINCT FROM tail_game_id) AS game_id_differences
 FROM data WHERE physical_status IS NOT NULL GROUP BY ALL ORDER BY ALL)
 TO 'history/bch/linked-physical.csv' (HEADER);

COPY (SELECT bet_txid,bet_vout,block_height,address,game_id,operator_win,linked_class,issues,cached_status,
 evidence_status,reused_across_sources,cache_conflict,sent_sats,reported_bet_sats,reported_refund_sats,
 reported_gap_sats,played_sats,regular_payout_sats,excess_returned_sats,unreturned_at_play_sats,claimed_total_sats,
 payout_txid_claim,attributable_sats,reimbursement_txid,reimbursement_sats,remaining_after_reimbursement_sats,
 prize_txid,prize_sats,announced_prize_txid,physical_status,settlement_txid,paid_bet_txid,paid_bet_vout
 FROM data WHERE excess_sats>0 OR reported_excess_sats<>0 OR reported_gap_sats<>0 OR overmax
 OR reimbursement_txid IS NOT NULL OR prize_txid IS NOT NULL OR announced_prize_txid IS NOT NULL
 OR evidence_status='conflict' OR (linked_class='review' AND reported_excess_sats IS NULL)
 OR physical_status='review_zero_claim_and_return'
 ORDER BY block_height,bet_txid,bet_vout) TO 'history/bch/linked-exceptions.csv' (HEADER);

-- Count both previously saved responses and new ones. A repeated record is distinct from a second outpoint.
COPY (
 SELECT cached_status,linked_class,linked_source,evidence_status,recorded,linked_processed,api_status,
   CASE WHEN api_matches=0 THEN 'absent' WHEN api_matches=1 THEN 'one' ELSE 'several' END AS response_records,
   record_conflict,reused_game_id,reused_across_sources,cache_conflict,
   count(*) AS outpoints,sum(api_matches) AS matched_records,countif(api_matches>0) AS matched_indices,
   countif(physical_status IS NOT NULL) AS prior_physical,
   countif(physical_status IS NOT NULL AND game_id IS DISTINCT FROM tail_game_id) AS different_prior_id,
   countif(reported_gap_sats>0) AS positive_gaps,
   sum(played_sats) AS played_sats,sum(regular_payout_sats) AS reported_regular_sats
 FROM data WHERE population='multiple' GROUP BY ALL ORDER BY ALL
) TO 'history/bch/linked-record-sources.csv' (HEADER);

-- Preserve both reports for each prior game even if the linked audit rejects, merges or omits it.
COPY (
 SELECT d.bet_txid,d.bet_vout,d.block_height,c.game_id AS prior_game_id,d.game_id AS current_game_id,
   d.linked_class,d.linked_source,d.evidence_status,d.recorded,d.api_matches,d.cache_conflict,
   d.record_conflict,d.reused_game_id,d.reused_across_sources,c.reported_bet_sats AS prior_bet,
   d.reported_bet_sats AS current_bet,c.refund_sats AS prior_refund,d.reported_refund_sats AS current_refund,
   c.regular_payout_sats AS prior_payout,d.reported_regular_sats AS current_payout,
   c.operator_win AS prior_win,d.operator_win AS current_win,d.reported_gap_sats,d.physical_status
 FROM data d JOIN cached c USING(bet_txid,bet_vout)
 WHERE d.population='multiple' AND c.game_status='recorded' ORDER BY d.block_height,d.bet_txid,d.bet_vout
) TO 'history/bch/linked-prior-games.csv' (HEADER);
SELECT checked(count(*)=409 AND count(DISTINCT(bet_txid,bet_vout))=409,'retain all previous multi games')
 FROM 'history/bch/linked-prior-games.csv';
