CREATE VIEW labels AS
 SELECT split_part(a,'=',2) AS bet_txid,split_part(b,'=',2)::INT AS nonfees,
 split_part(c,'=',2)::INT AS same_wallet,split_part(d,'=',2)::INT AS sqlite_outputs,
 split_part(e,'=',2)::INT AS funding_reuse,split_part(f,'=',2)::INT AS deposit_output_reuse
 FROM read_csv('history/qa/archive-labels.tsv',header=false,delim='\t',names=['a','b','c','d','e','f']);
CREATE VIEW texts AS
 SELECT split_part(a,'=',2) AS bet_txid,split_part(b,'=',2) AS input_addresses,
 split_part(c,'=',2) AS deposit_output_addresses,split_part(d,'=',2) AS spend_output_addresses
 FROM read_csv('history/qa/archive-addresses.tsv',header=false,delim='\t',names=['a','b','c','d']);
CREATE TEMP TABLE details AS
 SELECT r.bet_txid,r.bet_vout,r.chain_id_num,r.spend_hash,r.spend_id,r.first_id,
 r.marker_id,r.marker_count,r.marker_ids,r.recipient_evidence,l.same_wallet,
 a.input_addresses,a.deposit_output_addresses,a.spend_output_addresses
 FROM 'history/chain/recipient-review.parquet' r JOIN labels l USING(bet_txid) JOIN texts a USING(bet_txid);
SELECT checked(count(*)=34 AND count(DISTINCT bet_txid)=34 AND sum(same_wallet)=29,'Address coverage') FROM details;
COPY (FROM details ORDER BY bet_txid) TO 'history/qa/archive-addresses.csv' (HEADER);
