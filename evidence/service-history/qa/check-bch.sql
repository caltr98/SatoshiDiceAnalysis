-- Aggregate checks use independent outputs of the inventory, collector, cash reconstruction and payment trace.
SET memory_limit='256MiB';
CREATE TEMP TABLE periods AS FROM 'history/bch/bch-periods.csv';
CREATE TEMP TABLE cache AS FROM 'history/bch/bch-coverage.csv';
CREATE TEMP TABLE collection AS FROM '../bch-multi-output-980113/summary.csv'
 WHERE dimension='overall' AND category='all' AND result='total';
CREATE TEMP TABLE totals AS FROM 'history/bch/linked-totals.csv';
CREATE TEMP VIEW combined AS FROM totals WHERE population='all';
CREATE TEMP VIEW multi AS FROM totals WHERE population='multiple';
CREATE TEMP TABLE coverage AS FROM 'history/bch/linked-coverage.csv';
CREATE TEMP TABLE rates AS FROM 'history/bch/linked-payouts.csv';
CREATE TEMP TABLE tail AS FROM 'history/bch/linked-physical.csv';
CREATE TEMP TABLE upstream AS FROM 'history/qa/bch-server-audit.csv';
CREATE TEMP TABLE late_files AS FROM 'history/qa/bch-late-files.csv';
CREATE TEMP TABLE inputs AS FROM 'history/qa/bch-physical-inputs.csv';
CREATE TEMP TABLE proof AS FROM 'history/qa/bch-payment-proof.csv';
CREATE TEMP TABLE overlap_review AS FROM 'history/qa/bch-claim-overlap.csv';
CREATE TEMP TABLE previous_proof AS FROM 'history/qa/bch-proof-overlap.csv';
CREATE TEMP TABLE later AS FROM 'history/chain/reimbursements.csv';
CREATE TEMP TABLE links AS FROM 'history/qa/bch-repayment-links.csv';
CREATE TEMP TABLE cases AS FROM 'history/qa/bch-amount-candidates.csv';
CREATE TEMP TABLE rules AS FROM read_csv('history/register/historical-rules.csv',all_varchar=true);
CREATE TEMP TABLE base AS FROM read_csv('history/register/bch-rules.csv',all_varchar=true);
CREATE TEMP TABLE targets AS FROM 'history/chain/multi-targets.parquet';
CREATE TEMP TABLE transactions AS FROM '../bch-multi-output-980113/transaction-audit.parquet';
CREATE TEMP TABLE early_keys AS FROM 'history/qa/bch-early-keys.csv';
CREATE TEMP TABLE sources AS FROM 'history/bch/linked-record-sources.csv';
CREATE TEMP TABLE retained AS FROM 'history/bch/linked-prior-games.csv';
CREATE TEMP TABLE awards AS FROM 'history/qa/bch-prize-funding.csv';
CREATE TEMP TABLE award_keys AS FROM 'history/qa/bch-prize-candidates.csv';
CREATE TEMP TABLE prize_overlap AS FROM 'history/qa/bch-prize-overlap.csv';

COPY (
 WITH checks(item,observed,comparison) AS (VALUES
 ('pre-fork reference excluded from BCH',(SELECT min(block_height)>=478559 FROM targets)::INT,1),
 ('early outputs by address',(SELECT sum(deposits) FROM early_keys),(SELECT target_outputs FROM upstream)),
 ('early amount per address',(SELECT sum(sent_sats) FROM early_keys),(SELECT sum(sent_sats) FROM inputs WHERE deposit_source='early')),
 ('early referenced values',(SELECT sum(referenced_amounts) FROM early_keys),(SELECT sum(spent_by_845676) FROM early_keys)),
 ('operator responses by source',(SELECT sum(outpoints) FROM sources),(SELECT outpoints FROM multi)),
 ('indexed operator records',(SELECT sum(matched_indices) FROM sources),(SELECT api_matches FROM collection)),
 ('all operator record instances',(SELECT sum(matched_records) FROM sources),(SELECT sum(api_games-api_unexpected) FROM transactions)),
 ('submitted games by response',(SELECT sum(outpoints) FROM sources WHERE linked_processed),(SELECT processed FROM collection)),
 ('current operator evidence for earlier games',(SELECT count(*) FROM retained WHERE recorded),
    (SELECT sum(outpoints) FROM sources WHERE recorded AND cached_status='recorded')),
 ('no double count of earlier games',(SELECT count(DISTINCT(bet_txid,bet_vout)) FROM retained),(SELECT prior_games FROM multi)),
 ('earlier tail identities checked twice',(SELECT sum(different_prior_id) FROM sources),(SELECT sum(game_id_differences) FROM tail)),
 ('payment addresses checked for awards',(SELECT sum(deposits) FROM awards),(SELECT count(*) FROM award_keys)),
 ('individual award transactions',(SELECT count(DISTINCT prize_txid) FROM awards),(SELECT count(*) FROM prize_overlap)),
 ('unverified prizes overlap no ordinary payment',(SELECT countif(shares_candidate) FROM prize_overlap),0),
 ('all deposit keys',(SELECT outpoints FROM combined),(SELECT sum(outputs) FROM periods)),
 ('original amount sent',(SELECT sent_sats FROM combined),(SELECT sum(gross) FROM cache)),
 ('prior games',(SELECT prior_games FROM combined),(SELECT sum(recorded_games) FROM periods)),
 ('prior multi games',(SELECT prior_games FROM multi),409),
 ('ledger decisions preserved',(SELECT sum(ledger_wagers) FROM periods),1743861),
 ('single and multiple totals',(SELECT sum(outpoints) FROM totals WHERE population<>'all'),(SELECT outpoints FROM combined)),
 ('overall totals by source combination',(SELECT sum(outpoints) FROM coverage),(SELECT outpoints FROM combined)),
 ('all API transactions',(SELECT count(DISTINCT bet_txid) FROM transactions),(SELECT count(*) FROM targets)),
 ('deposit transaction identities',(SELECT count(*) FROM transactions ANTI JOIN targets USING(bet_txid,block_height)),0),
 ('unexpected input transactions',(SELECT count(*) FROM targets ANTI JOIN transactions USING(bet_txid,block_height)),0),
 ('linked multiple outputs',(SELECT outputs FROM collection),(SELECT sum(targets) FROM targets)),
 ('linked processed outputs',(SELECT processed FROM collection),(SELECT linked_processed FROM multi)),
 ('linked sent amount',(SELECT deposit_sats FROM collection),(SELECT sum(deposited_sats) FROM targets)),
 ('count game identities once',(SELECT recorded FROM combined),(SELECT overlaps+additional+cache_only FROM combined)),
 ('recorded games by source',(SELECT sum(recorded) FROM coverage),(SELECT recorded FROM combined)),
 ('wins and losses',(SELECT wins+losses FROM combined),(SELECT recorded FROM combined)),
 ('amount played',(SELECT sum(played_sats) FROM coverage),(SELECT played_sats FROM combined)),
 ('regular payments',(SELECT sum(reported_regular_sats) FROM coverage),(SELECT reported_regular_sats FROM combined)),
 ('excess returned or retained',(SELECT excess_sats FROM combined),(SELECT excess_returned_sats+unreturned_at_play_sats FROM combined)),
 ('rates by menu',(SELECT sum(recorded) FROM rates),(SELECT recorded FROM combined)),
 ('wins by menu',(SELECT sum(recorded) FROM rates WHERE operator_win),(SELECT wins FROM combined)),
 ('integer discrepancies',(SELECT sum(recorded-floor_matches) FROM rates),(SELECT payout_discrepancies FROM combined)),
 ('early deposit keys',(SELECT sum(deposits) FROM inputs WHERE deposit_source='early'),(SELECT target_outputs FROM upstream)),
 ('late block continuity',(SELECT sum(blocks) FROM late_files),980113-845676),
 ('all physical inputs',(SELECT sum(deposits) FROM inputs),(SELECT outpoints FROM multi)),
 ('input values classified',(SELECT sum(verified_spent_value+missing_spent_value) FROM inputs),
   (SELECT sum(deposits) FROM inputs WHERE has_spend)),
 ('physical deposit amount',(SELECT sum(sent_sats) FROM inputs),(SELECT sent_sats FROM multi)),
 ('payment proof coverage',(SELECT sum(deposits) FROM proof),(SELECT outpoints FROM multi)),
 ('payment proof amount',(SELECT sum(sent_sats) FROM proof),(SELECT sent_sats FROM multi)),
 ('recorded multi games',(SELECT sum(deposits) FROM proof WHERE recorded),(SELECT recorded FROM multi)),
 ('recorded multi stake',(SELECT sum(played_sats) FROM proof WHERE recorded),(SELECT played_sats FROM multi)),
 ('reported regular payout',(SELECT sum(regular_payout_sats) FROM proof WHERE recorded),(SELECT reported_regular_sats FROM multi)),
 ('reported excess returned',(SELECT sum(returned_excess_sats) FROM proof WHERE recorded),(SELECT excess_returned_sats FROM multi)),
 ('reported payout and excess',(SELECT sum(claimed_sats) FROM proof WHERE recorded),
      (SELECT reported_regular_sats+excess_returned_sats FROM multi)),
 ('unique amounts reviewed',(SELECT sum(deposits) FROM overlap_review),
      (SELECT sum(deposits) FROM proof WHERE status IN ('unique_ordinary_output','unique_separate_output'))),
 ('unique value reviewed',(SELECT sum(claimed_sats) FROM overlap_review),(SELECT sum(individually_matched_sats) FROM proof)),
 ('prior positive transfers',(SELECT sum(earlier_verified) FROM overlap_review),(SELECT sum(matched_outputs) FROM tail)),
 ('positive output identity',(SELECT sum(exact_prior_positive) FROM previous_proof),(SELECT sum(matched_outputs) FROM tail)),
 ('all prior transfer checks',(SELECT sum(deposits) FROM previous_proof),(SELECT sum(outpoints) FROM tail)),
 ('all earlier tail keys',(SELECT sum(prior_coverage) FROM proof),346),
 ('earlier tail value',(SELECT sum(attributed_sats) FROM tail),16306238989),
 ('later reimbursement counted once',(SELECT sum(reimbursement_sats) FROM later),(SELECT later_reimbursement_sats FROM combined)),
 ('confirmed reimbursement amount',(SELECT sum(separate_sats) FROM links WHERE support='game_and_chain'),
      (SELECT later_reimbursement_sats FROM combined)),
 ('unreimbursed on game 946144',(SELECT residual FROM links WHERE game_id=946144),
      (SELECT unaccounted_excess_sats FROM later WHERE game_id=946144)),
 ('prizes counted separately',(SELECT sum(documented_bonus) FROM cache),(SELECT verified_prize_sats FROM combined)),
 ('separate game 2355',(SELECT sum(regular_payout_sats) FROM cases WHERE game_id=2355),3150000000),
 ('cached register keys',(SELECT count(*) FROM base ANTI JOIN rules USING(rule_id,chain)),0),
 ('BCH menus with evidence',(SELECT count(*) FROM rules WHERE chain='BCH' AND component='multi_output_comparison'),
      (SELECT count(DISTINCT(regime,address,rule_threshold,multiplier)) FROM rates WHERE population='multiple')),
 ('register evidence targets',(SELECT count(DISTINCT betting_address) FROM rules WHERE chain='BCH'),
      (SELECT count(DISTINCT address) FROM periods)),
 ('register identity',(SELECT count(*) FROM rules),(SELECT count(DISTINCT rule_id) FROM rules))
 )
 SELECT item,observed,comparison,checked(observed=comparison,item) AS passed FROM checks ORDER BY item
) TO 'history/qa/checked-bch.csv' (HEADER);
