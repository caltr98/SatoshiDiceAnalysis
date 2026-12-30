CREATE VIEW c AS FROM 'history/chain/raw.parquet';
CREATE VIEW previous AS FROM 'outcomes.parquet';
CREATE VIEW sweeps AS FROM '../btc-settlement-end-20261215/sweeps.csv';
CREATE VIEW catalogue AS SELECT DISTINCT threshold,dice_address AS address FROM previous;
CREATE VIEW with_groups AS
 SELECT c.*,g.threshold,s.spend IS NOT NULL AS known_sweep,
        CASE WHEN spend_id IS NULL THEN 'unspent_by_tip'
             WHEN s.spend IS NOT NULL THEN 'known_sweep'
             WHEN target_vins>1 THEN 'shared_spend'
             WHEN marker_count>1 THEN 'multiple_markers'
             WHEN requested_n=1 AND requested_total>0 AND marker_count=1 THEN 'custom_recipient'
             WHEN requested_n=1 AND requested_total>0 THEN 'first_input'
             WHEN requested_n>1 THEN 'multiple_recipient_outputs'
             WHEN any_n=1 AND any_sats>0 THEN 'other_input'
             WHEN any_n>1 THEN 'several_funding_outputs'
             ELSE 'no_direct_match' END AS recipient_evidence,
        CASE WHEN target_vins=1 AND requested_n=1 AND requested_total>0 THEN requested_total END AS addressed_sats,
        CASE WHEN bet_height<=306727 THEN 'historical'
             WHEN chain_date<TIMESTAMP '2017-09-07 06:46:48' THEN 'extension'
             ELSE 'later' END AS source_period
 FROM c JOIN catalogue g USING(address) LEFT JOIN sweeps s ON c.spend_hash=s.spend;
