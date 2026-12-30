CREATE VIEW actors AS
SELECT bet_txid, bet_vout, block_height, stake_sats, target_canonical_base58, block_timestamp
FROM '../bch-refresh-980113/ledger/materialize/bundle/bch-bet-actor-assignments.parquet';

CREATE VIEW epochs AS
SELECT * FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/bch-rule-reconstruction/rule_epochs.parquet';

CREATE VIEW overrides AS
SELECT * FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/bch-rule-reconstruction/event_rule_overrides.parquet';

CREATE VIEW inputs AS
SELECT d.bet_txid,d.bet_vout,d.block_height,a.block_timestamp,d.stake_sats,
       d.target_canonical_base58 AS base58_address,d.target_outputs,
       coalesce(o.regime,e.regime) AS regime,coalesce(o.roll_threshold,e.roll_threshold) AS roll_threshold,
       coalesce(o.multiplier_decimal,e.multiplier_decimal) AS multiplier_decimal
FROM deposits d
JOIN actors a USING(bet_txid,bet_vout,block_height,stake_sats,target_canonical_base58)
LEFT JOIN overrides o ON o.bet_txid=d.bet_txid AND o.dice_address=d.target_canonical_base58
LEFT JOIN epochs e ON e.address=d.target_canonical_base58 AND d.block_height>=e.valid_from_height
    AND (e.valid_to_height IS NULL OR d.block_height<e.valid_to_height);

CREATE VIEW archive AS
SELECT o.* FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/official_games.parquet' o
SEMI JOIN deposits d ON d.bet_txid=o.deposit_txid AND d.bet_vout=o.deposit_vout;
