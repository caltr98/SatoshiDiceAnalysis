CREATE VIEW singles AS FROM 'history/chain/single.parquet';
CREATE VIEW raw AS FROM 'history/chain/raw.parquet';
CREATE VIEW targets AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/dice_outputs.parquet';
CREATE VIEW received AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/received.parquet';
CREATE VIEW sent AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/sent.parquet';
CREATE VIEW extension AS FROM '../../SatoshiDiceAnalysis/evidence/combined-analysis/btc-service-extension-wager-candidates.parquet';
CREATE MACRO checked(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
