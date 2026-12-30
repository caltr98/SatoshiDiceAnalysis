CREATE TEMP TABLE selected AS
 FROM 'history/qa/archive-keys.parquet' WHERE review='historical_no_unique_address';
SELECT checked(count(*)=34 AND bool_and(regexp_full_match(bet_txid,'[a-f0-9]{64}'))
 AND bool_and(regexp_full_match(spend_hash,'[a-f0-9]{64}')),'Address lookup identifiers') FROM selected;
CREATE MACRO ordered_addresses(source_name,hash,index_name) AS
 concat('(SELECT group_concat(address,''|'') FROM (SELECT coalesce(nullif(address,''''),''?'') AS address FROM ',
 source_name,' WHERE og_txid=''',hash,''' ORDER BY ',index_name,'))');
COPY (
 SELECT concat('SELECT ''',bet_txid,''' AS bet_txid,',
 ordered_addresses('inputs',bet_txid,'in_index'),' AS input_addresses,',
 ordered_addresses('outputs',bet_txid,'out_index'),' AS deposit_output_addresses,',
 ordered_addresses('outputs',spend_hash,'out_index'),' AS spend_output_addresses;') AS query
 FROM selected ORDER BY bet_txid
) TO 'history/qa/archive-address-lookups.sql' (HEADER false,DELIMITER '\t',QUOTE '');
