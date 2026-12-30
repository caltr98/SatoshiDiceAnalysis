-- The deposit index comes from the earlier reconstruction. The spender comes from the referenced outpoint.
CREATE TABLE bets AS FROM 'history/chain/bch-keys.parquet';
CREATE TABLE s AS FROM 'history/chain/bch-early-spends.parquet' UNION ALL FROM 'history/chain/bch-late-spends.parquet';
CREATE TABLE p AS FROM 'history/chain/bch-early-paid.parquet' UNION ALL FROM 'history/chain/bch-late-paid.parquet';
SELECT checked(count(*)=2756803 AND count(DISTINCT(bet_txid,bet_vout))=2756803 AND count(DISTINCT bet_txid)=55120
 AND count(DISTINCT address)=11 AND sum(sent_sats)=1869741151540 AND countif(block_height<=845676)=2659345,
 'complete BCH multiple-output cohort') FROM bets;
SELECT checked(count(*)=55120 AND count(DISTINCT bet_txid)=55120 AND count(DISTINCT block_height)>0,
 'complete deposit manifest') FROM 'history/chain/multi-targets.parquet';
SELECT checked(count(*)=0,'all deposits linked at their original height')
 FROM bets ANTI JOIN 'history/chain/multi-targets.parquet' USING(bet_txid,block_height);
SELECT checked(count(*)=0,'all deposit totals reproduced') FROM (
 SELECT bet_txid FROM bets JOIN 'history/chain/multi-targets.parquet' AS expected USING(bet_txid,block_height)
 GROUP BY bet_txid HAVING count(*)<>max(targets) OR sum(sent_sats)<>max(deposited_sats)
   OR min(bet_vout)<>min(first_vout) OR max(bet_vout)<>max(last_vout)
);
SELECT checked(count(*)=count(DISTINCT(bet_txid,bet_vout)) AND count(*)=count(DISTINCT(spend_hash,spend_vin))
 AND count(spend_vin)=count(*) AND count(bet_vout)=count(*) AND count(spend_hash)=count(*)
 AND count(spend_height)=count(*) AND min(spend_vin)>=0 AND max(spend_height)<=980113,
 'no double assignment of BCH inputs') FROM s;
SELECT checked(count(*)=count(DISTINCT spend_hash) AND count(*)=(SELECT count(DISTINCT spend_hash) FROM s)
 AND countif(paid IS NULL OR len(paid)=0)=0,'BCH spender transaction identity') FROM p;
SELECT checked(count(*)=0,'input-output transaction coverage') FROM s ANTI JOIN p USING(spend_hash,spend_height);

CREATE TABLE members AS
 SELECT b.*,s.spend_hash,s.spend_vin,s.spend_height,s.prev_sats
 FROM bets b LEFT JOIN s USING(bet_txid,bet_vout);
SELECT checked(count(*)=2756803 AND countif(spend_height<block_height OR prev_sats<>sent_sats)=0,
 'BCH heights or spent amount') FROM members;
CREATE TABLE multiplicity AS
 SELECT spend_hash,count(*) AS assigned_inputs,count(DISTINCT bet_txid) AS origin_transactions
 FROM members WHERE spend_hash IS NOT NULL GROUP BY spend_hash;
CREATE TABLE payouts AS
 SELECT p.spend_hash,p.spend_height,o.vout AS payment_vout,o.sats AS paid_sats,
        CASE WHEN len(o.recipients)=1 THEN o.recipients[1] END AS recipient
 FROM p,unnest(p.paid) f(o);
SELECT checked(count(*)=count(DISTINCT(spend_hash,payment_vout)) AND count(*)=count(paid_sats)
 AND count(payment_vout)=count(*) AND min(payment_vout)>=0 AND min(paid_sats)>=0,
 'payment identity, amounts') FROM payouts;
CREATE TEMP TABLE destinations AS
 SELECT recipient,cash_address(recipient) AS cash FROM (SELECT DISTINCT recipient FROM payouts WHERE recipient IS NOT NULL);
CREATE TEMP TABLE physical AS
 SELECT o.*,d.cash FROM payouts o LEFT JOIN destinations d USING(recipient);
CREATE TEMP TABLE by_player AS
 SELECT spend_hash,cash,count(*) AS outputs_to_player,sum(paid_sats)::BIGINT AS returned_to_player,
     min(payment_vout) AS first_output FROM physical WHERE cash IS NOT NULL GROUP BY ALL;
CREATE TEMP TABLE by_amount AS
 SELECT spend_hash,cash,paid_sats,count(*) AS outputs_at_amount,
        CASE WHEN count(*)=1 THEN min(payment_vout) END AS unique_output
 FROM physical WHERE cash IS NOT NULL GROUP BY ALL;
CREATE TEMP TABLE tx_summary AS
 SELECT spend_hash,spend_height,count(*) AS total_outputs,countif(cash IS NULL AND paid_sats>0) AS unreadable
 FROM physical GROUP BY ALL;

COPY (
 SELECT m.*,a.assigned_inputs,a.origin_transactions,t.total_outputs,t.unreadable
 FROM members m LEFT JOIN multiplicity a USING(spend_hash) LEFT JOIN tx_summary t USING(spend_hash,spend_height)
) TO 'history/chain/bch-physical-inputs.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
COPY (
 SELECT deposit_source,has_spend,shares_spend,count(*) AS deposits,
   count(DISTINCT bet_txid) AS deposit_transactions,count(DISTINCT spend_hash) AS spenders,
   sum(sent_sats) AS sent_sats,count(prev_sats) AS verified_spent_value,
   countif(has_spend AND prev_sats IS NULL) AS missing_spent_value,
   countif(unreadable>0) AS spending_tx_unknown_recipient,min(block_height) AS earliest,max(block_height) AS latest
 FROM (SELECT *,if(block_height<=845676,'early','late') AS deposit_source,spend_hash IS NOT NULL AS has_spend,
    assigned_inputs>1 AS shares_spend FROM 'history/chain/bch-physical-inputs.parquet')
 GROUP BY ALL ORDER BY ALL
) TO 'history/qa/bch-physical-inputs.csv' (HEADER);
