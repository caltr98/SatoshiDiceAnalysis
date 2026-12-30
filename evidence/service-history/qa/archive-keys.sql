CREATE TEMP TABLE focus AS
 SELECT bet_txid,bet_vout,coalesce(address,archive_address) AS address,
 coalesce(sent,archive_stake) AS sent,inventory,source_period,period,eligibility,
 coalesce(discovery,right(bet_txid,1) IN ('0','2','4','6','8','a','c','e')) AS discovery,
 bet_height,chain_date,spend_hash,spend_height,recipient_evidence,marker_count,
 first_n,any_n,marker_n,archive_target_inputs,recipient_outputs,
 CASE WHEN inventory<>'both' THEN inventory
 WHEN eligibility='no_identified_return' THEN 'unattributed'
 WHEN period='historical' THEN 'historical_no_unique_address'
 ELSE 'extension_two_outputs' END AS review
 FROM singles WHERE inventory<>'both' OR eligibility='no_identified_return'
 OR (eligibility='eligible' AND addressed_sats IS DISTINCT FROM payout_sats);
SELECT checked(count(*)=93953 AND count(DISTINCT (bet_txid,bet_vout))=93953,'Focus keys') FROM focus;
CREATE TEMP TABLE target_log AS
 SELECT f.bet_txid,count(*) AS archived_outputs,countif(t.out_index=f.bet_vout) AS same_vout,
 countif(t.out_index=f.bet_vout AND t.address=f.address AND round(t.amount*100000000)::BIGINT=f.sent) AS same_target,
 countif(t.out_index=f.bet_vout AND t.next_tx IS NOT DISTINCT FROM f.spend_hash) AS same_link
 FROM targets t JOIN focus f ON f.bet_txid=t.og_txid GROUP BY f.bet_txid;
CREATE TEMP TABLE keys AS
 SELECT f.bet_txid AS txid,'deposit' AS role FROM focus f
 UNION SELECT DISTINCT spend_hash,'spend' FROM focus WHERE spend_hash IS NOT NULL;
CREATE TEMP TABLE wallet_in AS
 SELECT k.txid,k.role,count(*) AS receipts,count(r.received_from) AS senders,
 min(block_height) AS received_height
 FROM received r JOIN keys k USING(txid) GROUP BY k.txid,k.role;
CREATE TEMP TABLE wallet_out AS
 SELECT k.txid,k.role,count(*) AS sent_rows,countif(s.sent_to='(fee)') AS fees,
 countif(s.sent_to<>'(fee)') AS nonfees
 FROM sent s JOIN keys k USING(txid) GROUP BY k.txid,k.role;
CREATE TEMP TABLE full_chain AS
 SELECT r.bet_txid,count(*) AS chain_targets,countif(f.bet_vout=r.bet_vout) AS same_chain_vout
 FROM raw r JOIN focus f USING(bet_txid) GROUP BY r.bet_txid;
COPY (
 SELECT f.*,t.* EXCLUDE(bet_txid),c.* EXCLUDE(bet_txid),
 d.receipts,d.senders,d.received_height,x.sent_rows AS deposit_sent_rows,x.nonfees AS deposit_nonfees,
 y.receipts AS spend_received_rows,z.sent_rows AS spend_sent_rows,z.fees AS spend_fees,z.nonfees AS spend_nonfees,
 e.legacy_status,e.payout_output_count,e.settlement_output_count
 FROM focus f LEFT JOIN target_log t USING(bet_txid) LEFT JOIN full_chain c USING(bet_txid)
 LEFT JOIN wallet_in d ON d.txid=f.bet_txid AND d.role='deposit'
 LEFT JOIN wallet_out x ON x.txid=f.bet_txid AND x.role='deposit'
 LEFT JOIN wallet_in y ON y.txid=f.spend_hash AND y.role='spend'
 LEFT JOIN wallet_out z ON z.txid=f.spend_hash AND z.role='spend'
 LEFT JOIN extension e ON e.bet_txid=f.bet_txid AND e.bet_vout=f.bet_vout
) TO 'history/qa/archive-keys.parquet' (FORMAT PARQUET);
