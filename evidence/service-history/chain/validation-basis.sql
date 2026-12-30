CREATE TABLE baseline AS FROM 'btc-evidence-complete.parquet';
CREATE TABLE extra AS FROM 'history/chain/fullchain-evidence.parquet';
CREATE TABLE blocks AS FROM 'history/register/btc-blocks.parquet';
CREATE VIEW c AS FROM 'history/chain/raw.parquet';
CREATE TABLE catalogue AS SELECT address,threshold FROM 'multipliers.csv';
CREATE TABLE sweeps AS FROM 'sweeps.csv';
SELECT checked(count(*)=4828612 AND count(DISTINCT(bet_txid,bet_vout))=4828612
 AND countif(NOT identity_agrees OR NOT spend_agrees)=0 AND count(independent_win)=4672656,
 'baseline identity') FROM baseline;
SELECT checked(count(*)=18 AND bool_and(b.payment_class='recipient_review' AND b.payout_sats=x.archive_payout
 AND x.cohort='two_recipient_outputs'),'overlap must be exactly the 18 two-output totals')
 FROM baseline b JOIN extra x USING(bet_txid,bet_vout);
SELECT checked(count(*)=1591303 AND count(DISTINCT(bet_txid,bet_vout))=1591303,'new evidence keys') FROM extra;
SELECT checked(count(*)=count(DISTINCT(time_source,height)) AND sum(payments)=2*4828612,'clock coverage') FROM blocks;

-- Multiple sources can describe a single payment. Preserve the earlier aggregate in its own field.
CREATE TEMP TABLE candidates AS
 SELECT bet_txid,bet_vout,threshold,discovery,block_height AS bet_height,spend_height,stake_sats AS sent,
   'original_individual' AS cohort,payout_sats AS paid,payment_class,payment_win,independent_win,roll_status,
   expanded_wins,integer_wins,simple_wins,lower_bits,truncated_losses,integer_losses,
   nearest_wins,ceiling_wins,nearest_losses,ceiling_losses,refund,
   recipient_evidence AS link_status,payout_sats AS older_attribution
 FROM baseline WHERE payment_class<>'recipient_review'
 UNION ALL
 SELECT bet_txid,bet_vout,threshold,discovery,bet_height,spend_height,sent,
   cohort,individual_sats,payment_class,payment_win,independent_win,roll_status,
   win_expanded,win_floor,win_simple,win_bound,loss_trunc,loss_floor,
   win_nearest,win_ceiling,loss_nearest,loss_ceiling,refund,
   link_status,archive_payout
 FROM extra;
SELECT checked(count(*)=6419897 AND count(DISTINCT (bet_txid,bet_vout))=6419897,'integrated non-overlap') FROM candidates;

-- Keep the original comparison, including the 18 disputed totals, for independent timing validation.
CREATE TEMP VIEW population AS
 SELECT bet_txid,bet_vout,threshold,discovery,block_height AS bet_height,spend_height,
        stake_sats AS sent,bet_date,spend_date,payout_sats AS paid,'original_comparison' AS cohort,
        payment_class,payment_win,independent_win,roll_status,expanded_wins,integer_wins,simple_wins,lower_bits,
        truncated_losses,integer_losses,nearest_wins,ceiling_wins,nearest_losses,ceiling_losses,refund,
        previous_wins,previous_losses,recipient_evidence AS link_status,protocol,old_win
 FROM baseline
 UNION ALL
 SELECT bet_txid,bet_vout,threshold,discovery,bet_height,spend_height,
        sent,chain_date,spend_date,individual_sats,cohort,payment_class,payment_win,independent_win,roll_status,
        win_expanded,win_floor,win_simple,win_bound,loss_trunc,loss_floor,
        win_nearest,win_ceiling,loss_nearest,loss_ceiling,refund,
        original_wins,original_losses,link_status,
        if(chain_date<DATE '2013-01-03','txid',if(chain_date<DATE '2014-06-20','txid:vout','positions_period')),NULL
 FROM extra;
CREATE MACRO hit(bits,mask) AS (bits&mask)=mask;
CREATE MACRO applicable(expected,observed) AS CASE WHEN expected THEN observed END;
CREATE MACRO unambiguous(label) AS label IN ('win_match','loss_match');
CREATE MACRO directly_returned(link_kind) AS link_kind IN ('first_input','custom_recipient');
