SELECT checked(count(*)=6421710 AND count(DISTINCT(chain_id_num,bet_vout))=count(*)
 AND countif(n_target=1)=4924325 AND count(spend_id)=6406304 AND count(DISTINCT address)=27
 AND countif(spend_id IS NULL AND (spend_hash IS NOT NULL OR spend_fee IS NOT NULL))=0
 AND countif(spend_id IS NOT NULL AND (spend_height<bet_height OR spend_id<=chain_id_num OR spend_hash IS NULL))=0
 AND min(sent)>=0 AND max(bet_height)<=762260 AND max(spend_height)<=762260
 AND countif(first_n>any_n OR first_sats>any_sats OR target_vins>spend_vins OR marker_count<marker_ids)=0
 AND countif(length(bet_txid)<>64 OR length(spend_hash)<>64)=0,
 'raw payment keys, linkage or height') FROM c;
SELECT checked(count(*)=6421710 AND countif(known_sweep)=1044 AND countif(n_target=1 AND known_sweep)=325,
 'address catalogue or sweep keys') FROM with_groups;
-- The original comparison contains 323. Two additional 32-satoshi outputs were absent from it.
SELECT checked(count(*)=325 AND countif(p.swept)=323 AND countif(p.old_win=0)=169
 AND countif(p.bet_txid IS NULL AND x.sent=32 AND x.bet_height=215107 AND x.spend_height=470777)=2,
 'original and additional sweep outputs') FROM (FROM with_groups WHERE n_target=1 AND known_sweep) x
 LEFT JOIN previous p USING(bet_txid,bet_vout);
SELECT checked(count(*)=0,'per-transaction sweep amount or input count')
FROM (SELECT s.spend FROM c JOIN sweeps s ON c.spend_hash=s.spend GROUP BY s.spend
      HAVING count(*)<>min(s.target_inputs) OR sum(sent)<>min(s.input_sats));
SELECT checked(count(*)=0,'Incomplete output portfolio')
FROM (SELECT chain_id_num FROM c GROUP BY chain_id_num HAVING count(*)<>min(n_target) OR min(n_target)<>max(n_target));
SELECT checked(count(*)=0,'Incomplete target spend portfolio')
FROM (SELECT spend_id FROM c WHERE spend_id IS NOT NULL GROUP BY spend_id
      HAVING count(*)<>min(target_vins) OR min(target_vins)<>max(target_vins));
