-- Every retained streak must reproduce its original trajectory, including
-- target crossings before the first raise. No dropped streak may reappear.
create temp view selected as from '@C@-kept.parquet';
create temp view expected as
select k.* from '../candidate/strategy/@C@-kept.parquet' k
where k.rule=1 or (k.rule=3 and k.raised) or (k.rule=2 and k.whole_key in
 (select whole_key from '../candidate/raises/@C@-labels.parquet' where label='Yes'));

select checked(count(*)=0,'Changed or misplaced streak') from (
 (from expected except all from selected) union all (from selected except all from expected)
);
select checked(count(*)=count(distinct(rule,whole_key)) and countif(
 n<2 or capital<opening or stake<opening or (rule<>1 and not raised))=0,
 'Duplicate or invalid streak') from selected;

create temp view prior_hits as
select h.* from '../candidate/strategy/@C@-hits.parquet' h
semi join selected using(rule,whole_key) where not h.side;
create temp view hits as from '@C@-hits.parquet' where not side;
select checked(count(*)=0,'First passage or funding changed') from (
 (from hits except all from prior_hits) union all (from prior_hits except all from hits)
);
select checked(count(*)=count(distinct(rule,whole_key,k)) and countif(
 required is null or required<opening or position is null or k not between 0 and 33)=0,
 'Duplicate or invalid first passage') from hits;

-- Verify the payment identity at the precision of the published tables.
select checked(count(*)=3 and countif(s.bets<>p.bets or s.streaks<>q.streaks
 or round(s.result,2)<>round(p.net_usd,2) or round(s.wagered,2)<>round(p.turnover_usd,2)
 or round(p.expected_usd+p.deviation_usd+p.difference_usd,2)<>round(p.net_usd,2)
 or p.incomplete_terms<>0)=0,'Payment totals differ')
from '@C@-streaks.csv' s join '@C@-payments.csv' p using(rule)
join '@C@-qa.csv' q using(rule) where not q.side;
