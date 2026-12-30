CREATE TABLE may AS FROM 'history/qa/btc-may-comparison.csv';
CREATE TABLE special AS FROM 'history/qa/btc-timing-exceptions.csv'
 WHERE threshold=1 AND regime='BTC-2';
CREATE TABLE extreme AS FROM 'history/qa/btc-extreme-thresholds.csv'
 WHERE threshold=1 AND regime='BTC-2';
CREATE TABLE latest AS FROM 'history/qa/btc-last-direct.csv';

-- A payment can appear under both clocks. Verify both the key and the returned amount.
SELECT check_rule(count(*)=244 AND count(DISTINCT(time_source,bet_txid,bet_vout))=244
 AND count(DISTINCT(bet_txid,bet_vout))=122 AND countif(independent_win IS FALSE)=244
 AND countif(truncated_losses=1 AND expanded_wins=0 AND paid=sent*268//65536)=244,
 'Threshold 1 loss exceptions') FROM special;
WITH counts AS (
  SELECT time_source,cohort,discovery,count(*) AS observed FROM special GROUP BY ALL
)
SELECT check_rule(count(*)=8 AND countif(observed=tested AND held.tested=held.rolls)=8,
 'Every tested threshold 1 return under BTC-2 follows the earlier loss formula')
 FROM counts FULL JOIN extreme held USING(time_source,cohort,discovery);
SELECT check_rule(count(*)=0,'Disagreement in repeated exception keys') FROM (
 SELECT bet_txid,bet_vout FROM special GROUP BY ALL
 HAVING count(DISTINCT(time_source))<>2 OR count(DISTINCT(discovery,cohort,sent,paid))<>1);

INSERT INTO rules BY NAME
 WITH observations AS (
   SELECT time_source,cohort,discovery,threshold,
          min(if(time_source='wager',bet_height,spend_height)) AS first_height,
          max(if(time_source='wager',bet_height,spend_height)) AS last_height,count(*) AS cases
   FROM special GROUP BY ALL
 )
 SELECT 'BTC' AS chain,address AS betting_address,'loss_exception' AS component,
        concat('btc-exception-1-',time_source,'-',cohort,'-',partition_name(discovery)) AS rule_id,
        'observed' AS evidence_status,concat(time_source,'_',partition_name(discovery)) AS time_basis,
        first_height,last_height,threshold,'268/65536' AS loss_return_rate,
        '../qa/btc-timing-exceptions.csv' AS source,
        concat(cohort,'. ',cases,' of ',tested,' comparable BTC-2 payments match the earlier BTC-1 loss formula. ',
               'All independent rolls indicate losses. The block assignment remains unchanged.') AS note
 FROM observations JOIN extreme USING(time_source,cohort,discovery,threshold) JOIN targets USING(threshold);

SELECT check_rule(count(*)=63 AND count(DISTINCT(time_source,cohort,discovery,threshold))=63
 AND countif(reference=tested AND tested<=within_window AND alternative_matches=alternative_by_roll
 AND original_matches=original_by_roll AND tested=alternative_matches+only_original+neither)=63
 AND sum(only_alternative_win) FILTER(cohort='original_comparison' AND time_source='spend' AND discovery)=116
 AND sum(only_alternative_win) FILTER(cohort='original_comparison' AND time_source='spend' AND NOT discovery)=103,
 'May candidate comparison') FROM may;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'may_comparison' AS component,
        concat('btc-may-',time_source,'-',cohort,'-',partition_name(discovery),'-',threshold) AS rule_id,
        if(tested>0,'observed','unresolved') AS evidence_status,concat(time_source,'_',partition_name(discovery)) AS time_basis,
        threshold,'../qa/btc-may-comparison.csv' AS source,
        concat(cohort,'. BTC-3a blocks. Of ',within_window,' payments, ',tested,' were comparable. ',
               'BTC-3a matched ',alternative_matches,' and BTC-3 matched ',original_matches,
               '. Only BTC-3a matched ',only_alternative_win,' wins and ',only_alternative_loss,
               ' losses. Only BTC-3 matched ',only_original,'. Neither matched ',neither,'.') AS note
 FROM may JOIN targets USING(threshold);

-- Several outpoints can share the last wager or spend height at a particular address.
SELECT check_rule(count(*)=count(DISTINCT(bet_txid,bet_vout)) AND count(*)=68
 AND count(DISTINCT address)=27 AND countif(last_settlement)=44
 AND countif(bet_height=414702 AND spend_height=414707 AND threshold=48000
 AND sent=10915276 AND individual_sats=14589894 AND amount_status='win_match')=1,'BTC endpoints') FROM latest;
SELECT check_rule(count(*)=27 AND countif(a.wager=b.wager AND a.spend=b.spend)=27,'Last direct heights')
 FROM (SELECT threshold,max(bet_height) AS wager,max(spend_height) AS spend FROM latest GROUP BY ALL) a
 JOIN (SELECT threshold,max(last_direct_wager) AS wager,max(last_direct_spend) AS spend FROM deposits GROUP BY ALL) b
 USING(threshold);

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'last_direct_return' AS component,
        concat('btc-last-',bet_txid,'-',bet_vout) AS rule_id,'observed' AS evidence_status,
        'deposit_to_spend' AS time_basis,chain_date AS valid_from_utc,spend_date AS valid_to_utc,
        bet_height AS first_height,spend_height AS last_height,threshold,'../qa/btc-last-direct.csv' AS source,
        concat(sent,' satoshis sent and ',individual_sats,' returned. ',amount_status,'. ',
               CASE WHEN last_wager AND last_settlement THEN 'Both final heights.'
                    WHEN last_wager THEN 'Final deposit height with a direct return.'
                    ELSE 'Final spend height with a direct return.' END,
               ' Matching a return alone leaves the roll unverified.') AS note
 FROM latest;
