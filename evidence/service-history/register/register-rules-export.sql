-- Leave the 330 cached records intact on disk. A notice distinguishes the player's
-- funding address from the casino's target address in the combined report.
SELECT check_rule(count(*)=330 AND count(DISTINCT rule_id)=330 AND countif(rule_id='bch-notice-65896829')=1,
 'cached BCH keys') FROM cash;
UPDATE cash SET note=replace(note,'Prizes go to betting addresses','Prizes go to the player''s funding address')
 WHERE rule_id='bch-notice-65896829';
CREATE TABLE additions AS FROM cash LIMIT 0;
INSERT INTO additions BY NAME
 SELECT 'BCH' AS chain,k.address AS betting_address,'separate_payout' AS component,
   'bch-separate-'||c.game_id AS rule_id,'observed' AS evidence_status,'payment_block' AS time_basis,
   c.paid_at AS valid_from_utc,c.paid_at AS valid_to_utc,c.payment_height AS first_height,
   c.payment_height AS last_height,'../qa/bch-amount-candidates.csv' AS source,
   concat('Game ',c.game_id,'. The claimed transaction paid ',c.regular_payout_sats,
          ' satoshis to the funding address at ',c.payment_txid,':',c.payment_vout,
          '. A separate transaction spent the deposit.') AS note
 FROM 'history/qa/bch-amount-candidates.csv' c JOIN 'history/chain/cash-keys.csv' k USING(game_id,bet_txid,bet_vout)
 JOIN 'history/qa/bch-game-claims.csv' d ON d.game_id=c.game_id AND d.hash=c.payment_txid
 WHERE c.game_id=2355 AND NOT d.ordinary AND d.claimed AND d.exact_claims=1;
INSERT INTO additions BY NAME
 SELECT 'BCH' AS chain,address AS betting_address,'reimbursement_candidate' AS component,
   'bch-possible-repayment-'||reported_game AS rule_id,'unresolved' AS evidence_status,'payment_block' AS time_basis,
   paid_at AS valid_from_utc,paid_at AS valid_to_utc,block_number AS first_height,block_number AS last_height,
   '../qa/bch-repayment-links.csv' AS source,
   concat('Reported game ',reported_game,'. The transfer ',announced_hash,':',vout,' paid ',separate_sats,
     ' satoshis to the second input address of ',bet_txid,':',bet_vout,
     '. The amount plus the reported cap identifies this deposit. Its game ID is unverified.') AS note
 FROM 'history/qa/bch-repayment-links.csv' WHERE reported_game=946123 AND game_id IS NULL;
INSERT INTO additions BY NAME
 SELECT 'BCH' AS chain,'promotion_claim' AS component,'bch-announced-prize-'||f.game_id AS rule_id,
    'unresolved' AS evidence_status,'payment_block' AS time_basis,p.utc AS valid_from_utc,p.utc AS valid_to_utc,
    f.block_number AS first_height,f.block_number AS last_height,'../qa/bch-prize-funding.csv' AS source,
    concat('The operator cited ',f.prize_txid,' for game ',f.game_id,'. Output 0 paid ',f.output_sats,
      ' satoshis to an address used as a first input on ',f.first_inputs,
      ' deposit(s) in the late export by this height. The game identifier cannot be assigned from the address.') AS note
 FROM 'history/qa/bch-prize-funding.csv' f JOIN 'history/chain/public-transfers.csv' p
 USING(game_id,prize_txid,block_number,vout) WHERE f.vout=0;
SELECT check_rule(count(*)=4 AND countif(component='promotion_claim')=2
 AND countif(component='separate_payout')=1 AND countif(component='reimbursement_candidate')=1,
 'payment evidence for four named games') FROM additions;

-- Only observed games enter these summaries. No interval of validity can be inferred from them.
CREATE TEMP TABLE evidence_by_rule AS
 SELECT regime,address,rule_threshold,multiplier,sum(recorded) AS games,sum(floor_matches) AS exact,
     sum(recorded) FILTER(operator_win) AS wins,sum(unexplained) AS unexplained
 FROM 'history/bch/linked-payouts.csv' WHERE population='multiple' GROUP BY ALL;
INSERT INTO additions BY NAME
 SELECT 'BCH' AS chain,address AS betting_address,'multi_output_comparison' AS component,
     concat('bch-multi-',regime,'-',address,'-',rule_threshold,'-',multiplier) AS rule_id,
     'observed' AS evidence_status,'game_records' AS time_basis,rule_threshold AS threshold,
     concat(rule_threshold,'/65536') AS probability,multiplier AS effective_multiplier,
     '../bch/linked-payouts.csv' AS source,
     concat('Regime ',regime,'. ',games,' recorded games, including ',coalesce(wins,0),
         ' wins. The integer floor reproduces ',exact,' reported ordinary amounts. The tested methods leave ',
         unexplained,' amounts unexplained. Chain payment checks are separate.') AS note
 FROM evidence_by_rule;
SELECT check_rule(sum(games)=(SELECT recorded FROM 'history/bch/linked-totals.csv' WHERE population='multiple')
 AND count(*)=(SELECT count(*) FROM additions WHERE component='multi_output_comparison'),
 'linked games by regime') FROM evidence_by_rule;

UPDATE rules SET probability=concat(threshold,'/65536') WHERE threshold IS NOT NULL;
SELECT check_rule(count(*)=count(DISTINCT rule_id) AND count(DISTINCT betting_address)=27
 AND countif(component='may_comparison')=63 AND countif(component='loss_exception')=8
 AND countif(component='last_direct_return')=68
 AND countif(component NOT IN ('published_fallback','published_loss'))=1744
 AND countif(component='published_fallback')=6 AND countif(component='published_loss')=4
 AND countif(component='payout_candidate')=297 AND countif(component='target_coverage')=54
 AND countif(component='menu_snapshot')=37 AND countif(component='minimum_change')=2
 AND countif(component IN ('winning_payment','loss_payment'))=838
 AND countif(component LIKE '%_run')=109 AND countif(component='unresolved_block')=64
 AND countif(component='clock_coverage')=(SELECT count(*) FROM clock_totals)
 AND countif(component='secret_coverage')=5 AND countif(component='roll_transition')=4
 AND countif(component='limit_notice')=10 AND countif(component='roll_protocol')=1
 AND countif(component='maximum_check')=1,'BTC component totals or duplicate rule IDs') FROM rules;

SELECT check_rule(count(*)=0,'Incomplete BTC row or unsupported interval') FROM rules
 WHERE chain IS DISTINCT FROM 'BTC' OR evidence_status IS NULL
 OR evidence_status NOT IN ('documented','observed','inferred','unresolved')
 OR component IS NULL OR source IS NULL OR time_basis IS NULL OR note IS NULL
 OR (betting_address IS NULL)<>(threshold IS NULL) OR (probability IS NULL)<>(threshold IS NULL)
 OR (first_height IS NULL)<>(last_height IS NULL)
 OR first_height::BIGINT>last_height::BIGINT OR last_height::BIGINT>762260
 OR valid_from_utc::TIMESTAMP>valid_to_utc::TIMESTAMP
 OR (time_basis IN ('formula_only','forum_display') AND (valid_from_utc IS NOT NULL OR first_height IS NOT NULL))
 OR (time_basis='formula_only' AND (effective_multiplier IS NULL OR loss_return_rate IS NULL))
 OR (maximum_stake_sats::BIGINT<0 AND evidence_status<>'unresolved')
 OR (component='menu_snapshot' AND time_basis='snapshot' AND advertised_multiplier IS NULL)
 OR (advertised_multiplier IS NOT NULL AND component<>'menu_snapshot')
 OR (component='unresolved_block' AND effective_multiplier IS NOT NULL)
 OR (component IN ('published_fallback','published_loss') AND (time_basis<>'snapshot'
     OR valid_from_utc IS NULL OR valid_from_utc IS DISTINCT FROM valid_to_utc
     OR first_height IS NOT NULL OR minimum_return_sats IS NOT NULL));

SELECT check_rule(count(*)=0,'Unmatched target') FROM rules r ANTI JOIN targets t
 ON r.betting_address=t.address AND r.threshold::BIGINT=t.threshold WHERE r.threshold IS NOT NULL;
SELECT check_rule(count(*)=0,'Incomplete address history') FROM (
 SELECT betting_address FROM rules WHERE betting_address IS NOT NULL GROUP BY ALL
 HAVING countif(component='payout_candidate')<>11 OR countif(component='target_coverage')<>2
 OR countif(component='menu_snapshot' AND time_basis='snapshot')<>1);
SELECT check_rule(sum(payments)=81 AND bool_and(return_type='principal'),'Temporary removal at threshold 64000')
 FROM episodes WHERE episode='between_edge_notices';

CREATE VIEW all_rules AS FROM rules UNION ALL BY NAME FROM cash UNION ALL BY NAME FROM additions;
SELECT check_rule(count(*)=count(DISTINCT rule_id) AND countif(chain='BCH')=330+(SELECT count(*) FROM additions)
 AND countif(chain='BTC')=(SELECT count(*) FROM rules),'Combined primary key') FROM all_rules;
COPY (FROM rules ORDER BY component,betting_address,first_height::BIGINT,valid_from_utc,rule_id)
 TO 'history/register/btc-rules.csv' (HEADER);
COPY (FROM all_rules ORDER BY chain DESC,component,betting_address,first_height::BIGINT,valid_from_utc,rule_id)
 TO 'history/register/historical-rules.csv' (HEADER);
CREATE TABLE saved AS FROM read_csv('history/register/btc-rules.csv',all_varchar=true);
CREATE TABLE published AS FROM read_csv('history/register/historical-rules.csv',all_varchar=true);
WITH difference AS (
 (FROM published EXCEPT ALL FROM all_rules) UNION ALL (FROM all_rules EXCEPT ALL FROM published)
 UNION ALL (FROM saved EXCEPT ALL FROM rules) UNION ALL (FROM rules EXCEPT ALL FROM saved)
)
SELECT check_rule(count(*)=0,'Exported fields changed on import') FROM difference;
