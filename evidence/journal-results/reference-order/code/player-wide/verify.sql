-- The primary and address runs isolate which parts must reproduce the
-- previous analysis exactly. This also catches any token/sequence mismatch.
create temp view old as from '../candidate/strategy/@C@-members.parquet';
create temp view revised as from '@C@-candidates.parquet';
select checked(count(*)=0,'changed primary progression membership') from (
 (select rule,whole_key,position,token,gaps from old where rule<>1 except all
  select rule,whole_key,position,token,gaps from revised where rule<>1)
 union all
 (select rule,whole_key,position,token,gaps from revised where rule<>1 except all
  select rule,whole_key,position,token,gaps from old where rule<>1)
);
select checked(count(*)=0,'changed Martingale labels') from (
 (select whole_key,test from '@C@.csv' except all
  select whole_key,test from '../candidate/raises/@C@-labels.parquet')
 union all
 (select whole_key,test from '../candidate/raises/@C@-labels.parquet' except all
  select whole_key,test from '@C@.csv')
);
-- The old profit program has a second slot for the historical partial
-- parallel sample. The complete comparison now has its own directory.
copy (from '@C@-members.parquet' where false) to '@C@-parallel-members.parquet';
