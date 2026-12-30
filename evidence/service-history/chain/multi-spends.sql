CREATE TEMP TABLE spent AS FROM 'history/chain/bch-early-spends.parquet';
SELECT checked(count(*)=count(DISTINCT (bet_txid,bet_vout)) AND count(*)=count(DISTINCT(spend_hash,spend_vin))
 AND min(spend_height)>=min(block_height) AND countif(spend_height<block_height OR spend_height>845676)=0,
 'input spend uniqueness or height') FROM spent JOIN target_tx USING(bet_txid);
CREATE TABLE tx_list AS SELECT spend_hash AS hash FROM spent GROUP BY spend_hash;
-- Four early operator claims conflict with the earlier ledger. Check the original funding addresses
-- against distinct payments of the reported amount, without assigning an unlinked payment to any game.
CREATE VIEW claims AS SELECT * FROM 'history/chain/cash-keys.csv' WHERE ledger_win<>operator_win;
CREATE TEMP VIEW cash AS FROM 'history/chain/cash-transfers.parquet';
CREATE TABLE addressees AS
 SELECT c.game_id,c.bet_txid,c.bet_vout,c.block_height,c.regular_payout_sats,
        list_distinct(flatten(list(i.owners))) AS owners
 FROM claims c JOIN cash t ON c.bet_txid=t.hash,unnest(t.sources) f(i) GROUP BY ALL;
