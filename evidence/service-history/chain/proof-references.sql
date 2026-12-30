CREATE TABLE pairs AS SELECT DISTINCT address,cashaddr FROM 'history/bch/bch-epochs.csv';
SELECT checked(count(*)=11 AND count(DISTINCT address)=11 AND count(DISTINCT cashaddr)=11
 AND countif(cash_address(address) IS DISTINCT FROM cashaddr OR cash_address(cashaddr) IS DISTINCT FROM cashaddr)=0,
 '11 documented game address pairs') FROM pairs;
SELECT checked(cash_address(NULL) IS NULL AND cash_address('bad') IS NULL
 AND cash_address('qz9cq5qeguz30nuynwt2ulq6cxt6gfklfv2djqj9lf')='bitcoincash:qz9cq5qeguz30nuynwt2ulq6cxt6gfklfv2djqj9lf',
 'missing or malformed destinations');
