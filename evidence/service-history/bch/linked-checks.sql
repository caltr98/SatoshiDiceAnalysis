SELECT checked(count(*)=55120 AND count(DISTINCT bet_txid)=55120 AND sum(target_outputs)=2756803
 AND sum(deposit_sats)=1869741151540 AND bool_and(target_outputs>1),'BCH transaction audit') FROM batches;
SELECT checked(count(*)=2756803 AND count(DISTINCT (batch_id,bet_vout))=2756803
 AND sum(sent_sats)=1869741151540,'BCH historical multiple-target inventory') FROM deposits;
SELECT checked(count(*)=count(DISTINCT (regime,address,rule_threshold)),'BCH multiple-target menu mapping') FROM menus;
SELECT checked(count(*)=504 AND countif(game_status='recorded')=409,'BCH prior multi coverage') FROM cached;
SELECT checked(count(*)=24876 AND count(DISTINCT game_id)=24876,'BCH prior game identities') FROM prior_ids;
SELECT checked(count(*)=2756803 AND countif(processed)=count(DISTINCT game_id) FILTER(processed)
 AND countif(processed IS NULL OR classification IS NULL OR api_matches IS NULL OR matched_operator IS NULL
 OR processed<>(classification IN ('win','loss','partial_win','partial_loss')))=0,
 'BCH linked output inventory and processed game identities') FROM observed;

-- Check the complete keys, addresses, block times, menu assignments and stakes independently of game status.
SELECT checked(count(*)=2756803 AND count(DISTINCT (a.batch_id,a.bet_vout))=2756803
 AND count(DISTINCT a.base58_address)=11 AND countif(a.record_id IS DISTINCT FROM a.bet_txid||':'||a.bet_vout)=0,
 'BCH outpoint, menu, amount or transaction metadata mismatch')
 FROM indexed a JOIN deposits d USING(batch_id,bet_vout) JOIN menus m USING(menu_id)
 WHERE d.sent_sats=a.stake_sats AND a.base58_address=m.address AND a.regime=m.regime
 AND a.rule_threshold=m.rule_threshold;

SELECT checked(countif((matched_operator AND NOT record_conflict AND NOT reused_game_id
 AND win_matches_roll AND observation_status='validated' AND game_id IS NOT NULL
 AND roll BETWEEN 0 AND 65535 AND operator_threshold=rule_threshold AND operator_win=(roll<rule_threshold)
 AND operator_bet_sats>0 AND operator_refund_sats>=0 AND stake_sats=operator_bet_sats+operator_refund_sats
 AND if(operator_win,operator_payout_sats>0,operator_payout_sats=0)
 AND (operator_refund_sats=0 OR operator_overmax)
 AND operator_win=(classification IN ('win','partial_win'))
 AND (operator_refund_sats>0)=(classification IN ('partial_win','partial_loss'))) IS NOT TRUE)=0,
 'Inconsistent processed BCH game') FROM observed WHERE processed;

CREATE TEMP TABLE recounted AS
 SELECT batch_id,count(*) AS outputs,countif(api_matches>0) AS found,countif(api_matches=0) AS missing,
 countif(api_matches>1) AS repeated,countif(matched_operator) AS matched,countif(processed) AS played,
 countif(processed AND operator_win) AS wins,countif(processed AND NOT operator_win) AS losses,
 countif(classification='conflict') AS conflicts,countif(classification='rejected_below_minimum') AS rejected,
 sum(stake_sats) AS sent,coalesce(sum(operator_bet_sats) FILTER(processed),0) AS executed,
 coalesce(sum(operator_refund_sats) FILTER(processed),0) AS refunded,
 coalesce(sum(operator_payout_sats) FILTER(processed),0) AS payout,sum(api_matches) AS records
 FROM indexed GROUP BY batch_id;
SELECT checked(count(*)=55120 AND countif(
 row(c.outputs,c.found,c.missing,c.repeated,c.matched,c.played,c.wins,c.losses,c.conflicts,c.rejected,
     c.sent,c.executed,c.refunded,c.payout,c.records)
 IS DISTINCT FROM
 row(t.target_outputs,t.api_indices,t.missing_indices,t.duplicate_indices,t.matched_outputs,t.processed_outputs,
     t.wins,t.losses,t.conflicts,t.rejected,t.deposit_sats,t.executed_sats,t.refunded_sats,t.reported_payout_sats,
     t.api_games-t.api_unexpected))=0,'BCH transaction subtotals')
 FROM recounted c JOIN batches t USING(batch_id);

SELECT checked(count(*)=1 AND row(sum(s.outputs),sum(s.transactions),sum(s.api_matches),sum(s.operator_records),
 sum(s.processed),sum(s.wins),sum(s.losses),sum(s.conflicts),sum(s.deposit_sats),sum(s.executed_sats),
 sum(s.refunded_sats),sum(s.reported_payout_sats)) IS NOT DISTINCT FROM
 (SELECT row(sum(outputs),count(*),sum(found),sum(matched),sum(played),sum(wins),sum(losses),sum(conflicts),
 sum(sent),sum(executed),sum(refunded),sum(payout)) FROM recounted),'BCH linked summary') FROM totals s;
DROP TABLE deposits;
