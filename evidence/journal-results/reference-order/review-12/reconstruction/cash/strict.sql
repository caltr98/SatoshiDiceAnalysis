select checked(count(*)=135 and count(transactions_kept)=135 and count(transactions)=135
 and sum(blocks)=980113-845676 and sum(hi-lo+1)=980113-845676
 and countif(lo<>prev_hi+1)=0,'require all frozen post-845676 input files and continuous heights')
from (select *,lag(hi) over(order by lo) as prev_hi from 'qa/BCH-late-inputs.csv');
select checked(count(*)=135,'require exactly one completed output part per late file')
from glob('cash/archive/late*.parquet');
