-- Keep scenarios separate. The address analysis includes all qualifying
-- sequences at each address, not just those with a simultaneous bet elsewhere.
copy (select 'reference' scenario,* from '@C@-comparison.csv'
 union all select 'latest',* from '../latest/@C@-comparison.csv'
 union all select 'shuffled',* from '../shuffled/@C@-comparison.csv'
 union all select 'address',* from '../address/@C@-comparison.csv')
 to '@C@-sensitivity.csv' (header);
copy (from '../latest/@C@-order-audit.csv' union all from '../shuffled/@C@-order-audit.csv')
 to '@C@-order-audit.csv' (header);
copy (from '@C@-streaks.csv' where rule=1 union all
 from '../candidate/strategy/@C@-streaks.csv' where rule<>1 order by rule)
 to '@C@-candidate-results.csv' (header);
select checked(count(*)=12 and count(distinct (scenario,rule))=12 and countif(
 streaks+unresolved+no_raise+missing_payments<>candidates or bets<2*streaks or reached>streaks
 or ahead>streaks or wagered<=0)=0,'sensitivity coverage') from '@C@-sensitivity.csv';
select checked(count(*)=2 and count(distinct paths_verified)=1 and count(distinct transactions)=1
 and countif(changed=0 or changed>transactions)=0,'order sensitivity population') from '@C@-order-audit.csv';
