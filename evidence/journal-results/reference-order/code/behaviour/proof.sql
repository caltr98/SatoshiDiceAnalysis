CREATE TEMP TABLE proof AS
 SELECT c.*,l.id IS NOT NULL AS spends_payment,
 CASE WHEN payout_height IS NULL THEN 'unknown'
      WHEN payout_height<next_h THEN 'earlier_block'
      WHEN payout_height=next_h THEN 'same_block'
      ELSE 'later_block' END AS settlement,
 CASE WHEN p>0 THEN 'positive' WHEN p=0 THEN 'zero' ELSE 'unknown' END AS payment
 FROM connected c LEFT JOIN linked l USING(id);
SELECT checked(count(*)=(SELECT count(raise) FROM responses) AND
 countif(payout_height<h OR (spends_payment AND payout_height>next_h))=0,
 'inconsistent transaction times') FROM proof;
COPY (SELECT y,payment,settlement,spends_payment,count(*) AS pairs,sum(raise) AS raises,
 countif(before_sats IS NOT NULL) AS adjusted_pairs,
 countif(next_multi) AS next_multiple FROM proof GROUP BY ALL ORDER BY ALL)
 TO '@C@/evidence.csv' (HEADER);
