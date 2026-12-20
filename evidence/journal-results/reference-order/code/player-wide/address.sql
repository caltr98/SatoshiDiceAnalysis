-- An address can change its quoted odds over time. Check the original
-- Flat memberships on the subset of histories that never change odds.
create temp table stable as select actor,game from '@C@-input.parquet'
 where reason in ('eligible','mixed_or_unknown_outcome') group by all
 having count(distinct (n,d))=1;
create temp view old as select whole_key,position,token,gaps from '../candidate/strategy/@C@-members.parquet'
 semi join stable using(actor,game) where rule=1;
create temp view revised as select whole_key,position,token,gaps from '@C@-candidates.parquet'
 semi join stable using(actor,game) where rule=1;
select checked(count(*)=0 and (select count(*) from old)>0,'stable address Flat membership') from (
 (from old except all from revised) union all (from revised except all from old)
);
