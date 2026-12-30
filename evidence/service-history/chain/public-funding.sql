-- Use the two identified blocks from public-transfers.csv. Inspect each input and both outputs.
CREATE TEMP TABLE cited AS FROM 'history/chain/public-transfers.csv';
CREATE TEMP TABLE awards AS
 SELECT t.hash AS prize_txid,t.block_number,t.block_timestamp::TIMESTAMP AS utc,
   t.inputs[1].spent_transaction_hash AS prev_hash,t.inputs[1].spent_output_index AS prev_vout,
   t.inputs[1].value::BIGINT AS prev_value,len(t.inputs) AS n_inputs,len(t.outputs) AS n_outputs,
   unnest(t.outputs) AS o
 FROM '../bch-refresh-980113/history/transactions_918677_919676.parquet' t
 WHERE block_number IN (919420,919609) AND hash IN (SELECT prize_txid FROM cited);
CREATE TEMP TABLE recipients AS
 SELECT c.game_id,c.prize_txid,c.block_number,c.utc,c.vout,c.output_sats,a.o.addresses[1] AS recipient,
   a.prev_hash,a.prev_vout,a.prev_value,a.prev_value-sum(c.output_sats) OVER(PARTITION BY c.prize_txid) AS fee_sats,
   a.n_inputs,a.n_outputs,len(a.o.addresses) AS owners
 FROM cited c JOIN awards a USING(prize_txid,block_number,utc)
 WHERE a.o.index=c.vout AND a.o.value=c.output_sats AND a.o.addresses::VARCHAR=c.destinations;
SELECT checked(count(*)=4 AND count(DISTINCT(prize_txid,vout))=4
 AND bool_and(n_inputs=1 AND n_outputs=2 AND owners=1 AND fee_sats=277),
 'announced payment hashes, outputs, recipient and fee') FROM recipients;
CREATE TEMP TABLE traced AS
 SELECT r.*,n.prize_txid AS next_prize_txid,n.game_id AS next_game_id
 FROM recipients r LEFT JOIN (SELECT DISTINCT prize_txid,game_id,prev_hash,prev_vout,prev_value FROM recipients) n
 ON n.prev_hash=r.prize_txid AND n.prev_vout=r.vout AND n.prev_value=r.output_sats;
SELECT checked(count(*)=4 AND count(next_game_id)=1 AND countif(game_id=9066425 AND vout=1 AND next_game_id=9066483)=1,
 'second announced transfer uses output 1 of the first') FROM traced;

-- Match the public cash address exactly against the late export. Retain every input position.
-- Restrict to deposits no later than each cited payment block, without guessing a campaign start.
CREATE TEMP TABLE history_hits AS
 SELECT r.game_id,r.prize_txid,r.vout,r.recipient,a.bet_txid,a.bet_vout,a.block_height,
        a.block_timestamp,a.stake_sats,a.target_canonical_base58 AS target,min(a.input_index) AS first_matching_input
 FROM traced r JOIN read_parquet('../bch-refresh-980113/ledger/materialize/assignment-work/bet-input-parts/alchemy-*.parquet') a
 ON r.recipient=a.raw_node AND a.block_height<=r.block_number GROUP BY ALL;
CREATE TEMP TABLE observed AS
 SELECT h.*,m.targets AS multi_targets FROM history_hits h
 LEFT JOIN 'history/chain/multi-targets.parquet' m USING(bet_txid,block_height);
SELECT checked(count(*)=count(DISTINCT(game_id,vout,bet_txid,bet_vout)) AND count(*)=34,
 'candidate outpoint identity') FROM observed;
COPY (FROM observed ORDER BY game_id,vout,block_height,bet_txid,bet_vout)
 TO 'history/qa/bch-prize-candidates.csv' (HEADER);
COPY (
 SELECT r.game_id,r.prize_txid,r.block_number,r.vout,r.recipient,r.output_sats,r.fee_sats,
    r.next_prize_txid,count(h.bet_txid) AS deposits,countif(h.first_matching_input=0) AS first_inputs,
    count(h.multi_targets) AS multiple_target_deposits,min(h.block_height) AS first_deposit,
    max(h.block_height) AS latest_deposit
 FROM traced r LEFT JOIN observed h USING(game_id,prize_txid,vout,recipient) GROUP BY ALL ORDER BY game_id,vout
) TO 'history/qa/bch-prize-funding.csv' (HEADER);
