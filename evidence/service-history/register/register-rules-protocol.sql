CREATE TABLE commitments AS FROM 'history/protocol/commitments.csv';
CREATE TABLE distinctions AS FROM 'history/qa/btc-protocol-days.csv';
CREATE TABLE examples AS FROM 'history/payouts/amount-coverage.csv';
SELECT check_rule(count(*)=count(DISTINCT day) AND countif(disclosed)=793 AND countif(verified)=793
  AND countif(disclosed AND position_hash IS NOT NULL)=0
  AND countif(NOT disclosed AND position_hash IS NULL)=1,'Commitment history') FROM commitments;
SELECT check_rule(sum(payments)=4828612 AND sum(threshold_1_exception)=4 AND count(*)=54,
 'Exception coverage') FROM examples;
SELECT check_rule(sum(informative)=sum(hash_only_support)+sum(indexed_support)
 AND sum(informative) FILTER(wager_day='2013-01-02')=3213
 AND sum(indexed_support) FILTER(wager_day='2013-01-03')=3613,'Protocol evidence') FROM distinctions;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'roll_protocol' AS component,'btc-indexed-message' AS rule_id,
        'documented' AS evidence_status,'announced_effective' AS time_basis,
        '2013-01-03 00:00:00' AS valid_from_utc,'txid:vout' AS roll_protocol,url AS source,
        'The message changed from the transaction hash to the hash, a colon and the decimal output index. The index starts at zero.' AS note
 FROM notices WHERE post_no='1002';

-- Group uninterrupted stretches separately to leave the missing disclosure visible.
CREATE TABLE disclosure_runs AS
 WITH flags AS (
    SELECT *,CASE WHEN position_hash IS NOT NULL THEN 'positions_period'
                  WHEN day<DATE '2013-01-03' THEN 'txid' ELSE 'txid:vout' END AS protocol
    FROM commitments
 )
 SELECT *,day-row_number() OVER (PARTITION BY protocol,disclosed ORDER BY day)::INT AS segment
 FROM flags;
INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'secret_coverage' AS component,concat('btc-secrets-',min(day)) AS rule_id,
        if(disclosed,'observed','unresolved') AS evidence_status,'commitment_dates' AS time_basis,
        min(day) AS valid_from_utc,max(day) AS valid_to_utc,protocol AS roll_protocol,
        '../protocol/commitments.csv' AS source,
        CASE WHEN disclosed THEN concat(count(*),' daily SHA-256 commitments matched the disclosed secrets.')
             WHEN protocol='positions_period' THEN concat(count(*),' days with paired commitments. The corresponding plaintext pairs are unavailable.')
             ELSE 'The archived entry is NULL. No roll can be checked for this date.' END AS note
 FROM disclosure_runs GROUP BY protocol,disclosed,segment;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'roll_evidence' AS component,
        concat('btc-protocol-',clean_id(replace(protocol,':','-')),'-',partition_name(discovery)) AS rule_id,
        'observed' AS evidence_status,concat('wager_',partition_name(discovery)) AS time_basis,
        min(wager_day) AS valid_from_utc,max(wager_day) AS valid_to_utc,protocol AS roll_protocol,
        '../qa/btc-protocol-days.csv' AS source,
        concat(sum(informative),' distinguishable results. The hash alone agrees in ',sum(hash_only_support),
               ' cases and the indexed message in ',sum(indexed_support),'.') AS note
 FROM distinctions GROUP BY protocol,discovery;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'roll_transition' AS component,
        concat('btc-protocol-',wager_day,'-',partition_name(discovery)) AS rule_id,
        'observed' AS evidence_status,concat('wager_',partition_name(discovery)) AS time_basis,
        wager_day AS valid_from_utc,wager_day AS valid_to_utc,
        least(first_hash_height,first_index_height) AS first_height,
        greatest(last_hash_height,last_index_height) AS last_height,protocol AS roll_protocol,
        '../qa/btc-protocol-days.csv' AS source,
        concat(informative,' distinguishable results. The hash alone agrees in ',hash_only_support,
               ' cases and the indexed message in ',indexed_support,'.') AS note
 FROM distinctions WHERE wager_day IN (DATE '2013-01-02',DATE '2013-01-03');

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'fixed_prize' AS component,
        concat('btc-fixed-',partition_name(discovery)) AS rule_id,'observed' AS evidence_status,
        concat('wager_',partition_name(discovery)) AS time_basis,threshold,64000 AS effective_multiplier,
        '../payouts/amount-coverage.csv' AS source,
        concat(threshold_1_exception,' of ',payments,' returns have different exact floor matches ',
               'when the 64000x prize replaces the ordinary threshold formula.') AS note
 FROM examples JOIN targets USING(threshold) WHERE threshold=1;
