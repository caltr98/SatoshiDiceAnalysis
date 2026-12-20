-- Replay every selected primary run from outpoints and verify all non-Flat
-- first-passage times against the original full progression trajectories.
create temp view selected as from '@C@-kept.parquet';
select checked(count(*)=count(distinct(rule,whole_key)) and countif(
 n<2 or capital<opening or stake<opening or (rule<>1 and not raised))=0,
 'Duplicate or invalid streak') from selected;
create temp view prior_hits as
select h.* from '../candidate/strategy/@C@-hits.parquet' h
semi join selected using(rule,whole_key) where not h.side and h.rule<>1;
create temp view hits as from '@C@-hits.parquet' where not side;
select checked(count(*)=0,'changed progression first passage') from (
 (from hits where rule<>1 except all from prior_hits) union all (from prior_hits except all from hits where rule<>1)
);
select checked(count(*)=count(distinct(rule,whole_key,k)) and countif(
 required is null or required<opening or position is null or k not between 0 and 33)=0,
 'Duplicate or invalid first passage') from hits;
select checked(count(*)=3 and countif(s.bets<>p.bets or s.streaks<>q.streaks
 or round(s.result,2)<>round(p.net_usd,2) or round(s.wagered,2)<>round(p.turnover_usd,2)
 or round(p.expected_usd+p.deviation_usd+p.difference_usd,2)<>round(p.net_usd,2)
 or p.incomplete_terms<>0)=0,'Payment totals differ')
from '@C@-streaks.csv' s join '@C@-payments.csv' p using(rule)
join '@C@-qa.csv' q using(rule) where not q.side;
select checked(count(*)=3 and countif(round(c.result-s.result,2)<>0 or round(c.wagered-s.wagered,2)<>0
 or c.streaks<>s.streaks or c.ahead<>s.ahead or c.bets<>s.bets or c.reached<>t.hits)=0,
 'sensitivity disagrees with main analysis')
from '@C@-comparison.csv' c join '@C@-streaks.csv' s using(rule)
join '@C@-targets.csv' t using(rule) join '@C@-grid.csv' g using(k) where not t.side and g.target=1;
