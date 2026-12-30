CREATE TEMP TABLE registered AS FROM read_csv('history/qa/archive-addresses.csv',header=true,
  types={'input_addresses':'VARCHAR','spend_output_addresses':'VARCHAR','deposit_output_addresses':'VARCHAR'});
CREATE TEMP VIEW additional AS SELECT bet_txid,bet_vout FROM 'history/chain/fullchain-evidence.parquet'
 WHERE link_status='unattributed';
CREATE TEMP TABLE requests AS
 SELECT r.bet_txid,r.bet_vout,r.chain_id_num,r.spend_hash,r.spend_id,r.first_id,r.marker_id,r.marker_count,
        r.marker_ids,r.sent,r.first_n,r.any_n,r.spend_vouts,r.spend_outputs,a.input_addresses,
        a.spend_output_addresses,a.recipient_evidence,a.same_wallet,
        CASE WHEN a.bet_txid IS NULL THEN 'absent_from_archive' ELSE 'original_individual' END AS cohort
 FROM 'history/chain/raw.parquet' r
 JOIN (SELECT bet_txid,bet_vout FROM registered UNION ALL FROM additional) h USING(bet_txid,bet_vout)
 LEFT JOIN registered a USING(bet_txid,bet_vout);
SELECT checked(count(*)=35 AND count(DISTINCT (bet_txid,bet_vout))=35 AND countif(first_n>0)=0
  AND countif(cohort='original_individual')=34,'indirect lookup population') FROM requests;
CREATE TEMP TABLE outputs AS
 WITH parts AS (SELECT *,string_split(spend_outputs,';') AS items FROM requests)
 SELECT bet_txid,bet_vout,generate_subscripts(items,1) AS ordinal,
        split_part(unnest(items),',',1)::BIGINT AS output_id,
        split_part(unnest(items),',',2)::BIGINT AS output_sats,
        split_part(unnest(items),',',3)::BIGINT AS script_type FROM parts;
SELECT checked(count(*)=(SELECT sum(spend_vouts) FROM requests),'all payout outputs parsed') FROM outputs;
CREATE TEMP TABLE sought AS
 SELECT first_id AS id FROM requests WHERE first_id>=0 UNION
 SELECT marker_id FROM requests WHERE marker_id>=0 UNION
 SELECT output_id FROM outputs WHERE output_id>=0;
COPY (SELECT id FROM sought ORDER BY id) TO 'history/chain/recipient-ids.txt' (HEADER false);
