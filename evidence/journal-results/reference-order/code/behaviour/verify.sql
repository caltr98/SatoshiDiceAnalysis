CREATE VIEW support AS FROM '@C@/model_support.csv';
CREATE VIEW counts AS FROM '@C@/next.csv';
CREATE VIEW reused AS FROM '@C@/@C@-first-reuse.csv';
CREATE VIEW report AS FROM '@C@/evidence.csv';
CREATE VIEW baseline AS FROM '@C@/baseline.csv';
CREATE VIEW old_support AS FROM '@C@-baseline/model_support.csv';
CREATE VIEW old_contrasts AS FROM '@C@-baseline/contrasts.csv';
CREATE VIEW expected AS SELECT * FROM '../previous/history/study/contrasts.csv'
 WHERE sample='@C@_utxo' AND endpoint='raise';
SELECT checked(count(*)>0 AND countif(a.estimate IS DISTINCT FROM b.estimate OR
 a.se IS DISTINCT FROM b.se OR a.low IS DISTINCT FROM b.low OR
 a.high IS DISTINCT FROM b.high)=0,'original coefficients or intervals changed')
 FROM old_contrasts a FULL JOIN expected b USING(term);
SELECT checked(count(*)=1 AND max(o.n)=(SELECT sum(adjusted_pairs) FROM baseline) AND
 max(o.n)=max(b.n) AND max(o.identities)=max(b.identities) AND max(o.strata)=max(b.strata),
 'previous regression sample')
 FROM old_support o CROSS JOIN '../previous/history/study/model_support.csv' b
 WHERE b.sample='@C@_utxo' AND b.endpoint='raise';
SELECT checked(count(*)=2 AND countif(
 prior_bets<>known_followup+unknown_followup OR known_followup<>continued+no_later OR
 continued<>next_stake+unclear_next_stake OR compared<>adjusted_pairs+unknown_prior_net OR
 compared<>next_stake OR compared<increases OR resolved_partial>resolved_multiple OR
 multi_increases>resolved_multiple OR split_increase>mixed_stakes)=0,'descriptive denominators') FROM counts;
SELECT checked(count(*)=1 AND max(n)=(SELECT sum(adjusted_pairs) FROM counts)
 AND max(n)=(SELECT sum(adjusted_pairs) FROM report),'adjusted denominator') FROM support;
SELECT checked(count(*)=2 AND countif(compared<>pairs OR increases<>raises)=0,
 'diagnostic denominator') FROM counts JOIN (SELECT y,sum(pairs) AS pairs,sum(raises) AS raises
 FROM report GROUP BY y) t USING(y);
SELECT checked(count(*)=1 AND max(same_identity)<=max(traced) AND max(traced)<=max(wager_winners),
 'first-win reuse denominator') FROM reused WHERE cohort='repeat';
SELECT checked('@C@'<>'BTC' OR countif(a.wager_winners IS DISTINCT FROM b.wager_winners OR
 a.same_identity IS DISTINCT FROM b.same_identity)=0,'BTC first prize reuse changed')
 FROM reused a FULL JOIN '../previous/history/@C@-first-reuse.csv' b USING(cohort);
