-- Run through archive.exe in inspect mode, using saved extracts only.
SET memory_limit='256MiB';
CREATE VIEW k AS FROM 'history/qa/archive-keys.parquet';
CREATE VIEW f AS FROM 'history/qa/archive-filtered.parquet';
CREATE VIEW a AS FROM 'history/chain/additional-keys.parquet';
CREATE VIEW r AS FROM 'history/chain/recipient-review.parquet';
CREATE VIEW c AS FROM 'history/qa/archive-addresses.csv';

CREATE TEMP TABLE checks (passed BOOLEAN);
INSERT INTO checks SELECT checked(count(*)=93953 AND count(DISTINCT bet_txid)=93953
 AND count(DISTINCT (bet_txid,bet_vout))=93953,'Archive key uniqueness') FROM k;
INSERT INTO checks SELECT checked(count(*)=93953 AND count(raw_id)=93952 AND count(DISTINCT raw_id)=93952
 AND countif(same_chain_vout=1 AND chain_targets=1 AND height_agrees AND time_agrees
   AND address_agrees AND stake_agrees)=93952,'Filtered file match')
 FROM k FULL JOIN f USING(bet_txid,bet_vout);
INSERT INTO checks SELECT checked(count(*)=93918 AND countif(a.chain_id_num=f.raw_id AND a.address=k.address
 AND a.sent=k.sent AND a.bet_height=k.bet_height
 AND a.spend_hash IS NOT DISTINCT FROM k.spend_hash)=93918,'Additional key agreement')
 FROM (FROM k WHERE review IN ('chain_only','unattributed','extension_two_outputs')) k
 FULL JOIN a USING(bet_txid,bet_vout) LEFT JOIN f USING(bet_txid,bet_vout);

INSERT INTO checks SELECT checked(count(*)=93761 AND min(bet_height)=177318 AND max(bet_height)=306688
 AND countif(source_period='historical')=93761 AND count(archived_outputs)=0
 AND count(receipts)=0 AND count(deposit_sent_rows)=0 AND count(spend_received_rows)=0
 AND count(spend_hash)=93730 AND count(DISTINCT spend_hash)=93729
 AND countif(spend_sent_rows=1 AND spend_fees=1 AND spend_nonfees=0)=93728
 AND count(DISTINCT spend_hash) FILTER (spend_sent_rows=spend_fees)=93728
 AND countif(recipient_evidence='known_sweep' AND sent=32 AND bet_height=215107
  AND spend_height=470777 AND spend_sent_rows IS NULL)=2
 AND countif(recipient_evidence='unspent_by_tip' AND spend_hash IS NULL)=31,
 'Chain-only archive coverage') FROM k WHERE review='chain_only';
INSERT INTO checks SELECT checked(count(*)=1 AND countif(sent=10000 AND receipts IS NULL AND deposit_sent_rows IS NULL
 AND chain_targets IS NULL AND spend_hash IS NULL AND bet_height IS NULL AND chain_date IS NULL
 AND same_target=1 AND bet_vout=0
 AND bet_txid='049f0d58f15f3251024e2690b650eb0a9a323b69ed25a1bf7e94b4fadcd4675d')=1,
 'Unmatched archive output') FROM k WHERE review='archive_only';

INSERT INTO checks SELECT checked(count(*)=139 AND countif(a.archive_payout=0 AND k.recipient_outputs=0)=139
 AND countif(k.period='historical' AND receipts=1 AND spend_sent_rows=spend_fees)=117
 AND countif(k.period='extension' AND legacy_status='resolved_loss' AND payout_output_count=0)=22
 AND countif(k.recipient_evidence='custom_recipient' AND k.marker_count=1 AND k.marker_n=1
  AND r.marker_sats=r.addressed_sats AND r.addressed_sats>0 AND r.identity_agrees
  AND r.spend_agrees AND r.marker_id<>r.first_id)=137
 AND countif(k.period='historical' AND k.recipient_evidence='first_input'
  AND k.marker_count=0 AND k.first_n=1 AND r.bet_txid IS NULL)=2,
 'Previously unattributed returns')
 FROM k JOIN a USING(bet_txid,bet_vout) LEFT JOIN r USING(bet_txid,bet_vout)
 WHERE k.review='unattributed';
INSERT INTO checks SELECT checked(count(*)=18 AND countif(r.recipient_evidence='first_input' AND r.first_n=1
 AND r.spend_vouts=2 AND r.recipient_outputs=2 AND r.payout_sats>r.addressed_sats
 AND r.identity_agrees AND r.spend_agrees)=18,'Extension totals')
 FROM k JOIN r USING(bet_txid,bet_vout) WHERE k.review='extension_two_outputs';

CREATE TEMP TABLE assignments AS
 SELECT c.*,k.spend_hash AS archived_spend,k.receipts,k.spend_nonfees,
  r.identity_agrees,r.spend_agrees,r.spend_vouts,r.first_n,r.any_n,r.any_sats,
  r.marker_n,r.marker_sats,r.addressed_sats,r.payout_sats,r.n_funding,
  c.chain_id_num=f.raw_id AND c.chain_id_num=r.chain_id_num AND c.spend_id=r.spend_id AS ids_match,
  split_part(c.input_addresses,'|',1)=split_part(c.spend_output_addresses,'|',1) AS text_first
 FROM (FROM k WHERE review='historical_no_unique_address') k FULL JOIN c USING(bet_txid,bet_vout)
 LEFT JOIN f USING(bet_txid,bet_vout) LEFT JOIN r USING(bet_txid,bet_vout);
INSERT INTO checks SELECT checked(count(*)=34 AND count(DISTINCT (bet_txid,bet_vout))=34
 AND countif(ids_match AND spend_hash=archived_spend AND identity_agrees AND spend_agrees
   AND receipts=1 AND spend_nonfees=1 AND payout_sats>0 AND spend_vouts=2
   AND addressed_sats IS NULL AND first_n=0)=34
 AND countif(same_wallet=1)=29 AND countif(same_wallet=1 AND text_first)=26
 AND countif(same_wallet=0 AND n_funding=0 AND first_id=-1 AND input_addresses='NULL')=1
 AND countif(recipient_evidence='multiple_markers' AND marker_ids=marker_count
   AND marker_n=1 AND marker_sats=payout_sats AND same_wallet=1)=3
 AND countif(recipient_evidence='other_input' AND any_n=1 AND any_sats=payout_sats AND text_first)=1
 AND countif(recipient_evidence='no_direct_match' AND text_first)=25,
 'Historical assignments') FROM assignments;

SELECT review,coalesce(period,source_period) AS period_name,recipient_evidence,
 count(*) AS outpoints,countif(discovery) AS even_hash,countif(NOT discovery) AS odd_hash,
 count(receipts) AS has_receipt,count(deposit_sent_rows) AS has_sent,
 count(DISTINCT spend_hash) AS distinct_spends,
 count(*) FILTER (spend_sent_rows=spend_fees) AS fee_only,
 count(*) FILTER (spend_nonfees=1) AS one_nonfee
 FROM k GROUP BY ALL ORDER BY 1,2,3;
