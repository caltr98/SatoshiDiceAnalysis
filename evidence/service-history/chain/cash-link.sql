-- The first refunded game's funding address identifies an output in each public transaction.
-- Search the complete existing BCH deposit census for the stated amount, then for the amount
-- implied by the observed transfer plus reported cap. A matching address need not be the first.
CREATE TEMP VIEW events AS FROM 'history/bch/bch-outpoints.parquet';
CREATE TEMP TABLE payments AS
 SELECT r.reported_game,r.announced_hash,r.block_number,r.paid_at,r.vout,r.recipient,r.sats,
        r.reported_sent,r.reported_played,r.sats+r.reported_played AS implied_sent,r.public_record
 FROM 'history/qa/bch-june-checks.csv' r JOIN 'history/chain/reimbursements.csv' a ON r.recipient=a.recipient;
SELECT CASE WHEN count(*)=2 AND count(DISTINCT announced_hash)=2 AND count(DISTINCT recipient)=1
 THEN true ELSE error('reimbursement recipient') END FROM payments;
CREATE TEMP TABLE possible AS
 SELECT p.*,e.bet_txid,e.bet_vout,e.sent_sats,e.block_time,e.block_height,e.address,
    e.ledger_win,e.game_status,e.game_id,e.reported_bet_sats,e.refund_sats,e.regular_payout_sats,
    e.settlement_txid,e.settlement_block_height,e.attributable_sats,
    e.sent_sats=p.reported_sent AS matches_public_amount,e.sent_sats=p.implied_sent AS matches_observed_plus_cap
 FROM payments p JOIN events e ON e.sent_sats IN (p.reported_sent,p.implied_sent);
CREATE TEMP TABLE address_checks AS
 SELECT p.*,x.input_index,x.raw_node,x.raw_node=p.recipient AS address_match
 FROM possible p LEFT JOIN '../bch-refresh-980113/ledger/materialize/assignment-work/bet-input-parts/*.parquet' x
    ON p.bet_txid=x.bet_txid AND p.bet_vout=x.bet_vout AND p.sent_sats=x.stake_sats
    AND p.block_height=x.block_height AND p.address=x.target_canonical_base58;
SELECT CASE WHEN countif(input_index IS NULL)=0 THEN true ELSE error('missing funding index') END FROM address_checks;
COPY (
 SELECT reported_game,reported_sent,implied_sent,matches_public_amount,matches_observed_plus_cap,
    count(DISTINCT(bet_txid,bet_vout)) AS outputs,
    count(DISTINCT(bet_txid,bet_vout)) FILTER(block_height<=block_number) AS through_payment,
    count(DISTINCT(bet_txid,bet_vout)) FILTER(block_height<=block_number AND address_match) AS address_matches
 FROM address_checks GROUP BY ALL ORDER BY ALL
) TO 'history/qa/bch-repayment-search.csv' (HEADER);

COPY (
 SELECT reported_game,bet_txid,bet_vout,sent_sats,block_time,block_height,address,game_id,game_status,
    input_index,recipient,reported_played,reported_bet_sats,refund_sats,regular_payout_sats,
    settlement_txid,settlement_block_height,attributable_sats,ledger_win,
    announced_hash,vout,paid_at,block_number,sats AS separate_sats,sent_sats-reported_played-sats AS residual,
    matches_public_amount,matches_observed_plus_cap,
    CASE WHEN game_id=reported_game THEN 'game_and_chain' ELSE 'chain_candidate_no_cached_id' END AS support,
    public_record
 FROM address_checks WHERE block_height<=block_number AND address_match ORDER BY paid_at,input_index
) TO 'history/qa/bch-repayment-links.csv' (HEADER);
SELECT CASE WHEN count(*)=2 AND count(DISTINCT(bet_txid,bet_vout))=2
 AND countif(reported_game=946144 AND game_id=946144 AND residual=799768 AND input_index=0)=1
 AND countif(reported_game=946123 AND game_id IS NULL AND residual=0 AND input_index=1)=1
 THEN true ELSE error('reimbursement evidence requires review') END FROM 'history/qa/bch-repayment-links.csv';

-- Check the archived outcomes against all available claimed, separate and ordinary transactions.
CREATE TEMP TABLE claim_keys AS SELECT * FROM 'history/chain/cash-keys.csv'
 WHERE game_status='amount_conflict' OR ledger_win<>operator_win OR overmax;
CREATE TEMP VIEW cash AS FROM 'history/chain/cash-transfers.parquet';
CREATE TEMP VIEW payment_owners AS
 SELECT c.bet_txid,c.bet_vout,list_distinct(flatten(list(i.owners))) AS owners
 FROM claim_keys c JOIN cash t ON c.bet_txid=t.hash,unnest(t.sources) f(i) GROUP BY ALL;
CREATE TEMP VIEW by_output AS
 SELECT c.game_id,c.game_status,c.bet_txid,c.bet_vout,c.block_height,c.sent_sats,c.reported_bet_sats,
        c.regular_payout_sats,c.refund_sats,c.attributable_sats,c.ledger_win,c.operator_win,c.batch_size,
        t.hash,t.block_number,o.vout,o.sats,o.recipients,
        t.hash=c.settlement_txid AS ordinary,t.hash=c.payout_txid_claim AS claimed,
        list_has_any(d.owners,o.recipients) AS funding_address,
        list_has_any(d.owners,o.recipients) AND t.hash=c.payout_txid_claim AND o.sats=c.regular_payout_sats AS exact_claim
 FROM claim_keys c JOIN payment_owners d USING(bet_txid,bet_vout)
 JOIN cash t ON t.hash IN (c.settlement_txid,c.payout_txid_claim,c.separate_txid),unnest(t.paid) p(o);
COPY (
 SELECT game_id,game_status,bet_txid,bet_vout,block_height,sent_sats,reported_bet_sats,
        regular_payout_sats,refund_sats,attributable_sats,ledger_win,operator_win,batch_size,hash,block_number,
        ordinary,claimed,count(*) AS outputs,countif(funding_address) AS linked_outputs,
        coalesce(sum(sats) FILTER(funding_address),0) AS linked_total,countif(exact_claim) AS exact_claims
 FROM by_output GROUP BY ALL ORDER BY game_id,block_number,hash
) TO 'history/qa/bch-game-claims.csv' (HEADER);
SELECT CASE WHEN count(DISTINCT game_id)=12 AND countif(game_id=2355 AND NOT ordinary AND claimed
  AND linked_outputs=1 AND linked_total=3150000000 AND exact_claims=1)=1 THEN true
  ELSE error('Game 2355 separate payout') END FROM 'history/qa/bch-game-claims.csv';
FROM 'history/qa/bch-repayment-search.csv';
