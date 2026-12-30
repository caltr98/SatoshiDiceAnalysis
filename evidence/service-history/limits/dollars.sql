-- Export the limits actually applied in each calendar period at the daily UTC rate.
set timezone='UTC';
create macro valid(q,msg) as if(coalesce(q,false),true,error(msg));
create temp table menu as
 select 'BTC' as chain,* from read_csv('limits/BTC-menu.txt',delim=' ',auto_detect=false,header=false,
 columns={'lo':'INT','hi':'INT','g':'INT','num':'BIGINT','den':'BIGINT','minimum':'BIGINT','ceiling':'BIGINT','rate_exact':'INT'})
 union all
 select 'BCH' as chain,* from read_csv('limits/BCH-applied.txt',delim=' ',auto_detect=false,header=false,
 columns={'lo':'INT','hi':'INT','g':'INT','num':'BIGINT','den':'BIGINT','minimum':'BIGINT','ceiling':'BIGINT','rate_exact':'INT'});
select valid(count(*)=count(distinct(chain,lo,hi,g)) and countif(ceiling<minimum or minimum<=0)=0,'menus') from menu;
create temp table dates as
 select distinct 'BTC' as chain,h,dt,price from '../BTC.parquet'
 union select distinct 'BCH',h,dt,price from '../BCH.parquet'
 union select distinct chain_id,settled,settle_date,close_rate from 'dated.parquet' where settled is not null;
select valid(count(*)=count(distinct(chain,h)) and countif(price<=0 or price is null)=0,'dates') from dates;
create temp table blocks as
 select d.*,m.lo,m.hi from dates d join (select distinct chain,lo,hi from menu) m on d.chain=m.chain and d.h between m.lo and m.hi;
select valid(count(*)=count(distinct(chain,h)) and count(*)=(select count(*) from dates),'periods') from blocks;
create temp table quoted as
 with days as (select chain,lo,hi,dt,price,min(h) as first_observed,max(h) as last_observed
 from blocks group by all)
 select chain,dt as day_utc,lo as period_first_block,hi as period_last_block,first_observed,last_observed,
 g as game,num as multiplier_numerator,den as multiplier_denominator,
 (num/den)::decimal(26,12) as multiplier,(price/1e12)::decimal(26,12) as usd_per_unit,
 (minimum::hugeint*price/1e20)::decimal(26,8) as minimum_usd,
 (ceiling::hugeint*price/1e20)::decimal(26,8) as maximum_usd
 from days join menu using(chain,lo,hi);
select valid(count(*)=count(distinct(chain,day_utc,period_first_block,game)) and
 countif(minimum_usd<=0 or maximum_usd<minimum_usd)=0,'dollar ranges') from quoted;
copy (from quoted order by chain desc,day_utc,period_first_block,game)
 to 'limits/daily-limits-usd.csv' (header);
copy (select * exclude(bet_txid,bet_vout) from 'limits/dated-usd.csv' order by h,g,game_id,stake_usd,sent_usd)
 to 'limits/observations-usd.csv' (header);
copy (select chain,count(*) as game_day_periods,count(distinct day_utc) as dates,count(distinct game) as games,
 count(distinct period_first_block) as periods,min(day_utc) as first_day,max(day_utc) as last_day
 from quoted group by chain order by chain desc) to 'limits/coverage-usd.csv' (header);
