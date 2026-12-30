CREATE TABLE cases AS FROM read_csv('history/chain/cash-keys.csv',header=true,
  types={'separate_txid':'VARCHAR','settlement_txid':'VARCHAR','payout_txid_claim':'VARCHAR'});
CREATE TABLE notices AS SELECT * FROM (VALUES
 (946144,'ba81d3438891677c6c9ec9c235a780aa6cdfc51f155f4a83ef8d465dcaaaa777',3448799768::BIGINT,750000000),
 (946123,'b2f190041254e12f3452498d77cada0a91dda05a402c912fef50cd2ea35cf4b0',1000000000,750000000)
 ) t(reported_game,announced_hash,reported_sent,reported_played);
CREATE TABLE requested AS
 SELECT bet_txid AS hash FROM cases UNION SELECT settlement_txid FROM cases WHERE settlement_txid IS NOT NULL
 UNION SELECT separate_txid FROM cases WHERE separate_txid IS NOT NULL
 UNION SELECT payout_txid_claim FROM cases WHERE payout_txid_claim IS NOT NULL
 UNION SELECT announced_hash FROM notices;
SELECT checked(count(*)=288 AND countif(sent_sats=1000000000)=276,'reimbursement keys') FROM cases;
