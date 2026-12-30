-- Keep period and game comparisons in full. Express the range of each
-- candidate in dollars at the observed daily rates within its own period.
set timezone='UTC';
create temp table found as
select b.g,b.regime,b.h,a.price,a.day,
 case when b.h<=568537 then 'original' when b.h<578372 then 'before_rejections'
 when b.h<600580 then 'minimum_rejections' when b.h<=627750 then 'first_menus'
 when b.h<640933 then 'spring_change' else 'later_menus' end period_id
from 'limits/evidence.parquet' b join 'ledger/BCH-unresolved-events.parquet' a using(bet_txid,bet_vout);
create temp table ranges as select g,period_id,regime,min(h) as first_output_block,max(h) as last_output_block,
 min(day) as first_day,max(day) as last_day,count(*) as outputs,min(price) as lo,max(price) as hi
 from found group by all;
select if(sum(outputs)=4504944 and min(lo)>0,true,error('candidate prices')) from ranges;
copy (select a.g as game,a.period_id,a.regime,r.first_output_block,r.last_output_block,r.first_day,r.last_day,
 row_number() over(partition by a.g,a.period_id,a.regime order by a.minimum_candidate_sats) as candidate_rank,
 (a.minimum_candidate_sats::hugeint*r.lo/1e20)::decimal(26,8) as lowest_daily_usd,
 (a.minimum_candidate_sats::hugeint*r.hi/1e20)::decimal(26,8) as highest_daily_usd,
 a.* exclude(g,regime,period_id,minimum_candidate_sats)
 from 'limits/minimum-comparison.csv' a join ranges r on a.g=r.g and a.period_id=r.period_id
 and a.regime is not distinct from r.regime and a.outputs=r.outputs order by game,first_output_block,candidate_rank)
 to 'limits/minimum-evidence-usd.csv' (header);
select if((select count(*) from 'limits/minimum-evidence-usd.csv')=(select count(*) from 'limits/minimum-comparison.csv'),true,error('minimum comparison groups'));
copy (select a.g as game,a.period_id,a.regime,r.first_output_block,r.last_output_block,r.first_day,r.last_day,
 row_number() over(partition by a.g,a.period_id,a.regime order by a.cap_candidate_sats) as candidate_rank,
 (a.cap_candidate_sats::hugeint*r.lo/1e20)::decimal(26,8) as lowest_daily_usd,
 (a.cap_candidate_sats::hugeint*r.hi/1e20)::decimal(26,8) as highest_daily_usd,
 a.* exclude(g,regime,period_id,cap_candidate_sats)
 from 'limits/maximum-comparison.csv' a join ranges r on a.g=r.g and a.period_id=r.period_id
 and a.regime is not distinct from r.regime and a.outputs=r.outputs order by game,first_output_block,candidate_rank)
 to 'limits/maximum-evidence-usd.csv' (header);
select if((select count(*) from 'limits/maximum-evidence-usd.csv')=(select count(*) from 'limits/maximum-comparison.csv'),true,error('maximum comparison groups'));
copy (select case when last_output_block<578372 then 'Before block 578372' when last_output_block<=627750 then '578372 to 627750'
 else 'After block 627750' end as blocks,candidate_rank,sum(outputs)::bigint as outputs,
 sum(accepted_below_candidate)::bigint as recorded_below,sum(improperly_admitted)::bigint as rejections_at_or_above,
 sum(paid_below_candidate)::bigint as direct_payments_below,
 sum(positive_ledger_below_candidate)::bigint as positive_ledger_below
 from 'limits/minimum-evidence-usd.csv' group by 1,2 order by min(first_output_block),2)
 to 'limits/minimum-counts.csv' (header);
