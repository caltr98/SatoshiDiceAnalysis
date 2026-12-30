-- An output remains in the census even when no return can be assigned.
CREATE TEMP VIEW integrated AS
 SELECT c.bet_txid,c.bet_vout,c.chain_id_num,c.address,g.threshold,c.bet_height,c.chain_date,c.sent,c.n_target,
        c.spend_hash,c.spend_height,c.spend_date,c.target_vins,c.discovery,
        coalesce(a.cohort,'outside_comparison') AS cohort,
        CASE WHEN c.spend_hash IS NULL THEN 'unspent'
             WHEN sw.spend IS NOT NULL THEN 'consolidation'
             WHEN c.sent=0 THEN 'zero_value'
             ELSE coalesce(a.link_status,'unattributed') END AS linkage,
        directly_returned(linkage) AND c.target_vins=1 AND c.requested_n=1 AND c.requested_total>0 AS direct,
        CASE WHEN direct THEN c.requested_total END AS individual_sats,
        a.older_attribution AS archive_sats,a.paid AS compared_sats,
        CASE WHEN direct THEN a.payment_class
             WHEN a.paid IS NOT NULL THEN 'indirect_attribution'
             ELSE linkage END AS amount_status,
        CASE WHEN direct THEN a.payment_win END AS payment_win,a.independent_win,a.roll_status,
        CASE WHEN direct THEN a.expanded_wins END AS win_mask,
        CASE WHEN direct THEN a.truncated_losses END AS loss_mask,
        CASE WHEN direct THEN a.refund END AS refund_mask,
        w.regime AS wager_rule,w.timing_status AS wager_support,
        s.regime AS spend_rule,s.timing_status AS spend_support,
        CASE WHEN payment_win IS NOT NULL AND bit_count(w.rule_mask)=1 THEN
             hit(if(payment_win,win_mask,loss_mask),w.rule_mask) END AS matches_wager_rule,
        CASE WHEN payment_win IS NOT NULL AND bit_count(s.rule_mask)=1 THEN
             hit(if(payment_win,win_mask,loss_mask),s.rule_mask) END AS matches_spend_rule
 FROM c JOIN catalogue g USING(address) LEFT JOIN sweeps sw ON sw.spend=c.spend_hash
 LEFT JOIN candidates a USING(bet_txid,bet_vout)
 LEFT JOIN blocks w ON w.time_source='wager' AND w.height=c.bet_height
 LEFT JOIN blocks s ON s.time_source='spend' AND s.height=c.spend_height;

SELECT checked(count(*)=6419897 AND countif(c.sent<>a.sent OR c.bet_height<>a.bet_height
 OR c.spend_height IS DISTINCT FROM a.spend_height OR c.discovery<>a.discovery OR g.threshold<>a.threshold)=0,
 'census source identity') FROM c JOIN candidates a USING(bet_txid,bet_vout) JOIN catalogue g USING(address);
COPY (FROM integrated) TO 'history/chain/btc-outpoints.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);
CREATE VIEW unified AS FROM 'history/chain/btc-outpoints.parquet';
SELECT checked(count(*)=6421710 AND count(DISTINCT (bet_txid,bet_vout))=6421710
 AND count(DISTINCT address)=27 AND countif(n_target=1)=4924325 AND countif(n_target>1)=1497385
 AND countif(linkage='unspent')=15406 AND countif(linkage='consolidation')=1044
 AND countif(amount_status='indirect_attribution')=34 AND countif(amount_status='zero_value')=2
 AND countif(cohort='outside_comparison')=1813 AND countif(cohort='two_recipient_outputs')=18
 AND countif(direct AND individual_sats IS DISTINCT FROM compared_sats)=0
 AND countif(NOT direct AND (individual_sats IS NOT NULL OR payment_win IS NOT NULL))=0
 AND countif(direct AND (amount_status IS NULL OR target_vins<>1 OR individual_sats<=0))=0,
 'unique keys, attribution, sweeps and unused outputs') FROM unified;
SELECT checked(count(*)=0,'all outputs of a transaction share a partition')
 FROM (SELECT bet_txid FROM unified GROUP BY bet_txid
       HAVING count(*)<>max(n_target) OR min(n_target)<>max(n_target) OR min(discovery)<>max(discovery));
SELECT checked(count(*)=0,'no duplicate spend counted as an individual payment')
 FROM (SELECT spend_hash FROM unified WHERE direct GROUP BY spend_hash HAVING count(*)>1);

COPY (
 SELECT cohort,linkage,amount_status,discovery,count(*) AS payments,sum(sent) AS sent_sats,
    count(individual_sats) AS direct_amounts,sum(individual_sats) AS individual_sats,
    count(payment_win) AS payment_binary,countif(payment_win=independent_win) AS corroborated,
    countif(payment_win<>independent_win) AS conflicts,countif(matches_wager_rule) AS aligned_on_wager,
    countif(NOT matches_wager_rule) AS disagrees_on_wager,countif(matches_spend_rule) AS aligned_on_spend,
    countif(NOT matches_spend_rule) AS disagrees_on_spend
 FROM unified GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-outpoint-counts.csv' (HEADER);

COPY (
 WITH ranked AS (
   SELECT *,max(bet_height) OVER(PARTITION BY address) AS last_wager_height,
          max(spend_height) OVER(PARTITION BY address) AS last_spend_height
   FROM unified WHERE direct
 )
 SELECT address,threshold,bet_txid,bet_vout,bet_height,chain_date,sent,spend_hash,spend_height,spend_date,
        individual_sats,linkage,amount_status,wager_rule,spend_rule,
        bet_height=last_wager_height AS last_wager,spend_height=last_spend_height AS last_settlement
 FROM ranked WHERE bet_height=last_wager_height OR spend_height=last_spend_height
 ORDER BY threshold,bet_height,bet_txid,bet_vout
) TO 'history/qa/btc-last-direct.csv' (HEADER);

COPY (
 SELECT threshold,address,linkage,amount_status,count(*) AS n,count(DISTINCT spend_hash) AS spends,
        sum(sent) AS sent_sats,min(bet_height) AS from_block,max(bet_height) AS to_block,
        min(spend_height) AS first_spend,max(spend_height) AS last_spend
 FROM unified WHERE bet_height>(SELECT max(bet_height) FROM unified WHERE direct)
    OR spend_height>(SELECT max(spend_height) FROM unified WHERE direct)
 GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-after-last.csv' (HEADER);
