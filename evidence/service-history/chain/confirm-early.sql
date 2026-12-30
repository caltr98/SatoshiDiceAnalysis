-- Reconstruct the early BCH deposit subset without relying on the API or subsequent spends.
CREATE TEMP TABLE early_deposits AS FROM 'history/chain/bch-keys.parquet' WHERE block_height<=845676;
CREATE TEMP TABLE txs AS FROM 'history/chain/multi-targets.parquet' WHERE block_height<=845676;
SELECT checked(count(*)=2659345 AND count(DISTINCT (bet_txid, bet_vout))=2659345
 AND count(DISTINCT bet_txid)=52892 AND sum(sent_sats)=(SELECT sum(deposited_sats) FROM txs),
 'early deposit coverage') FROM early_deposits JOIN txs USING (bet_txid,block_height);
CREATE TEMP TABLE early_inputs AS FROM 'history/chain/bch-early-spends.parquet';
CREATE TEMP TABLE early_paid AS SELECT spend_hash,spend_height,len(paid) AS outputs FROM 'history/chain/bch-early-paid.parquet';
CREATE TEMP TABLE early_links AS
 SELECT d.*,s.spend_hash,s.spend_vin,s.spend_height,s.prev_sats,p.outputs
 FROM early_deposits d LEFT JOIN early_inputs s USING(bet_txid,bet_vout)
 LEFT JOIN early_paid p USING(spend_hash,spend_height);
SELECT checked(count(*)=2659345 AND countif(spend_hash IS NOT NULL AND
 (outputs IS NULL OR outputs=0 OR spend_vin IS NULL OR spend_height<block_height OR spend_height>845676
  OR prev_sats<>sent_sats))=0,'early BCH chain identities') FROM early_links;
COPY (
 SELECT address,count(*) AS deposits,sum(sent_sats) AS sent_sats,count(spend_hash) AS spent_by_845676,
  countif(spend_hash IS NULL) AS pending_at_845676,count(prev_sats) AS referenced_amounts,
  count(DISTINCT spend_hash) AS spenders,min(spend_height) AS first_spend,max(spend_height) AS last_spend
 FROM early_links GROUP BY ALL ORDER BY address
) TO 'history/qa/bch-early-keys.csv' (HEADER);
