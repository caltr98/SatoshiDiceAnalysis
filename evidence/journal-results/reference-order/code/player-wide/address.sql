create temp view old as select whole_key,position,token,gaps from '../candidate/strategy/@C@-members.parquet' where rule=1;
create temp view revised as select whole_key,position,token,gaps from '@C@-candidates.parquet' where rule=1;
select checked(count(*)=0,'changed address Flat membership') from (
 (from old except all from revised) union all (from revised except all from old)
);
