CREATE TEMP TABLE labels AS FROM read_csv('history/chain/recipient-map.tsv',header=true,delim='\t',
 columns={'id':'BIGINT','label':'VARCHAR'},quote='',escape='');
SELECT checked(count(*)=count(DISTINCT id) AND count(*)=(SELECT count(*) FROM sought),
 'numeric address lookup coverage') FROM labels;

CREATE TEMP TABLE compared AS
 SELECT r.* EXCLUDE(spend_outputs),o.ordinal-1 AS payment_vout,o.output_id,o.output_sats,o.script_type,
        f.label AS chain_first,m.label AS chain_marker,s.label AS chain_destination,
        nullif(split_part(input_addresses,'|',1),'NULL') AS archive_first,
        nullif(split_part(spend_output_addresses,'|',o.ordinal),'NULL') AS archive_destination,
        archive_first=archive_destination AS archive_equal,
        f.label=s.label AS chain_equal,f.label=archive_first AS same_first_text,
        archive_destination=s.label AS same_output_text
 FROM requests r JOIN outputs o USING(bet_txid,bet_vout)
 LEFT JOIN labels f ON f.id=r.first_id LEFT JOIN labels s ON s.id=o.output_id
 LEFT JOIN labels m ON m.id=r.marker_id;
SELECT checked(count(*)=(SELECT count(*) FROM outputs),'label join coverage') FROM compared;
COPY (FROM compared ORDER BY bet_txid,bet_vout,payment_vout) TO 'history/qa/btc-recipient-map.csv' (HEADER);

COPY (
 WITH per_key AS (
   SELECT cohort,bet_txid,bet_vout,recipient_evidence,same_wallet,first_id>=0 AS has_first,
          bool_or(archive_equal) AS archive_reuse,bool_or(chain_equal) AS numeric_map_reuse,
          bool_or(same_first_text) AS same_first_text,bool_and(same_output_text) AS same_output_order
   FROM compared GROUP BY ALL
 )
 SELECT cohort,recipient_evidence,has_first,same_wallet,archive_reuse,numeric_map_reuse,
        same_first_text,same_output_order,count(*) AS deposits
 FROM per_key GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-recipient-totals.csv' (HEADER);
