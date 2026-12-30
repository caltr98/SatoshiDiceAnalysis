CREATE TABLE focus AS FROM 'history/qa/archive-keys.parquet'
 WHERE period='historical' AND inventory='both';
SELECT checked(count(*)=151 AND bool_and(regexp_full_match(bet_txid,'[a-f0-9]{64}'))
 AND bool_and(regexp_full_match(spend_hash,'[a-f0-9]{64}')),'Lookup identifiers') FROM focus;
-- Materialize only equality indicators. The original wallet labels stay private.
COPY (
 SELECT concat('SELECT ''',bet_txid,''' AS bet_txid,',
 'count(s.sent_to) AS nonfees,sum(CASE WHEN r.received_from=s.sent_to THEN 1 ELSE 0 END) AS same_wallet,',
 '(SELECT count(*) FROM outputs WHERE og_txid=''',spend_hash,''') AS sqlite_outputs,',
 '(SELECT count(*) FROM outputs x JOIN inputs i ON i.og_txid=r.txid AND i.address=x.address ',
 'WHERE x.og_txid=''',spend_hash,''') AS funding_reuse,',
 '(SELECT count(*) FROM outputs x JOIN outputs b ON b.og_txid=r.txid AND b.address=x.address ',
 'WHERE x.og_txid=''',spend_hash,''') AS deposit_output_reuse ',
 'FROM satoshi_tx_received r LEFT JOIN satoshi_tx_sent s ON s.txid=''',spend_hash,''' AND s.sent_to<>''(fee)'' ',
 'WHERE r.txid=''',bet_txid,''' GROUP BY r.txid;') AS query
 FROM focus ORDER BY bet_txid
) TO 'history/qa/archive-lookups.sql' (HEADER false,DELIMITER '\t',QUOTE '');
