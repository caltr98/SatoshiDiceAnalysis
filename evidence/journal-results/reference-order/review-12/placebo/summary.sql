-- Run from review-12/placebo against the released CSVs with DuckDB.
set threads=2;
set memory_limit='4GB';
create temp view trials as
 select 'BTC' as chain,* from 'BTC-counts.csv'
 union all select 'BCH',* from 'BCH-counts.csv';
create temp view original as
 select 'BTC' as chain,* from '../../results/matching/reference-BTC-summary.csv'
 union all select 'BCH',* from '../../results/matching/reference-BCH-summary.csv';
create temp view units as from read_csv_auto('*-groups.csv');
create temp view shared as from read_csv_auto('*-shared.csv');

select if(count(*)=400 and count(distinct(chain,rule,seed))=400 and
 countif(rule in (2,3) and seed between 0 and 99 and retained>0
 and players between 1 and retained and bets>=2*retained
 and missing>=0 and no_raise>=0 and unresolved>=0
 and candidates=missing+no_raise+unresolved+retained)=400,true,error('trial partition'))
 from trials;
select if(count(*)=4 and countif(
 t.candidates=r.candidates and t.missing=r.missing_payments and t.no_raise=r.no_raise
 and t.unresolved=r.unresolved and t.retained=r.streaks and t.bets=r.bets and t.players=r.players)=4,
 true,error('unpermuted replay')) from trials t join original r using(chain,rule) where t.seed=0;
select if(count(*)=2 and count(distinct chain)=2 and countif(
 fixed_bets+mutable_bets+unknown_or_incomplete=if(chain='BTC',6355783,4372822)
 and fixed_groups<groups and fixed_players<players and mutable_bets>0)=2,
 true,error('strata')) from units;
select if(count(*)=2 and count(distinct chain)=2 and sum(coalesce(inconsistent_transactions,0))=0
 and sum(inconsistent_bets)=0,true,error('shared draw inconsistency')) from shared;
copy (
 select chain,rule, max(retained) filter(seed=0) observed,
 count(*) filter(seed>0) permutations,
 min(retained) filter(seed>0) minimum,quantile_cont(retained,0.025) filter(seed>0) q025,
 median(retained) filter(seed>0) midpoint,quantile_cont(retained,0.975) filter(seed>0) q975,
 max(retained) filter(seed>0) maximum from trials group by chain,rule order by chain desc,rule
) to 'summary.csv' (header true);
from 'summary.csv';
