CREATE VIEW s AS FROM 'history/chain/single.parquet';

COPY (
 SELECT inventory,source_period,period,eligibility,count(*) AS payments,
        countif(NOT identity_agrees) AS amount_or_target_mismatch,
        countif(NOT spend_agrees) AS spend_mismatch,
        countif(archive_height<>bet_height) AS height_mismatch,
        countif(archive_date<>chain_date) AS time_mismatch,
        countif(archive_spend_height<>spend_height) AS spend_height_mismatch,
        countif(archive_fee<>spend_fee) AS recorded_fee_mismatch,
        countif(archive_target_inputs<>target_vins) AS target_count_mismatch,
        countif(addressed_sats=payout_sats) AS direct_equal,
        countif(addressed_sats<>payout_sats) AS direct_unequal,
        countif(addressed_sats IS NULL) AS no_unique_direct,
        min(bet_height) AS first_bet,max(bet_height) AS last_bet,
        min(spend_height) AS first_spend,max(spend_height) AS last_spend
 FROM s GROUP BY ALL ORDER BY inventory,source_period,eligibility
) TO 'history/chain/coverage.csv' (HEADER);

COPY (
 SELECT source_period,threshold,address,discovery,n_target=1 AS single,recipient_evidence,
        count(*) AS payments,sum(sent)::HUGEINT AS sent_sats,count(addressed_sats) AS direct_matches,
        countif(addressed_sats=sent) AS direct_principal,
        countif(addressed_sats=sent-10000) AS direct_principal_less_10k,
        countif(addressed_sats=sent-50000) AS direct_principal_less_50k,
        countif(addressed_sats>sent) AS direct_above_principal,
        min(bet_height) AS first_bet,max(bet_height) AS last_bet,
        min(spend_height) AS first_spend,max(spend_height) AS last_spend
 FROM with_groups GROUP BY ALL ORDER BY threshold,source_period,single,recipient_evidence,discovery
) TO 'history/chain/funding.csv' (HEADER);

COPY (
 SELECT inventory,source_period,threshold,address,discovery,recipient_evidence,
        count(*) AS payments,min(sent) AS min_sent,max(sent) AS max_sent,countif(sent=0) AS zero_sent,
        min(bet_height) AS first_bet,max(bet_height) AS last_bet,
        min(spend_height) AS first_spend,max(spend_height) AS last_spend,
        countif(addressed_sats>sent) AS direct_above_principal,countif(addressed_sats=sent) AS direct_principal,
        countif(addressed_sats IS NOT NULL AND addressed_sats<sent) AS direct_below_principal
 FROM s WHERE inventory<>'both' GROUP BY ALL ORDER BY threshold,source_period,inventory,recipient_evidence,discovery
) TO 'history/chain/outside-archive.csv' (HEADER);

COPY (
 SELECT * FROM s WHERE marker_count>0 OR recipient_outputs>1 OR (period='extension' AND payout_sats<>funding_return_sats)
  OR (inventory='both' AND (NOT spend_agrees OR NOT identity_agrees OR archive_height<>bet_height OR archive_date<>chain_date))
  OR (eligibility='eligible' AND addressed_sats IS DISTINCT FROM payout_sats)
) TO 'history/chain/recipient-review.parquet' (FORMAT PARQUET);
