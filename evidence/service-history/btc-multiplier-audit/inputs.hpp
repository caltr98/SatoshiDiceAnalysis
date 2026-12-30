#pragma once

// Keep the cached rolls apart from their legacy (sender-only) payment attribution.
inline constexpr char sources[] = R"SQL(
CREATE VIEW accepted AS FROM '../identity-980113/SatoshiDiceAnalysis/evidence/satoshidice/btc-fairness-wagers/btc-fairness-wager-events.parquet';
CREATE VIEW rejected AS FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/btc-fairness-wagers/btc-fairness-wager-exclusions.parquet';
CREATE VIEW extension AS FROM '../../SatoshiDiceAnalysis/evidence/combined-analysis/btc-service-extension-wager-candidates.parquet';
CREATE VIEW games AS FROM '../../SatoshiDiceAnalysis/evidence/combined-analysis/combined-dice-chances.parquet' WHERE chain_id='BTC';
CREATE VIEW menu AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/dice_chances.parquet';
CREATE VIEW targets AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/dice_outputs.parquet';
CREATE VIEW received AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/received.parquet';
CREATE VIEW sent AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/sent.parquet';
CREATE VIEW keyed AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/btc_candidates_hmac.parquet';
CREATE VIEW days AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/btc_candidates_two_day.parquet';
CREATE VIEW sweeps AS FROM read_csv('../btc-settlement-end-20261215/sweeps.csv', header=true);
CREATE VIEW late AS FROM read_csv('../btc-settlement-end-20261215/later-payments-and-sweeps.csv', header=true);
CREATE VIEW separate AS FROM read_csv('../btc-settlement-end-20261215/separate-payment-candidates.csv',header=true);
CREATE VIEW endpoints AS FROM read_csv('../btc-settlement-end-20261215/addresses.csv',header=true);
ATTACH '../btc-settlement-end-20261215/end.duckdb' AS closure (READ_ONLY);
)SQL";
