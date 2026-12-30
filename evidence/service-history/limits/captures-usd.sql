-- Convert the source menus separately from the reconstructed daily limits.
set timezone='UTC';
create temp view conversion as select chain_id,date as day,round(close_usd*1e12)::bigint as price
 from '../../../../../same-block-december/evidence/prices/daily-chain-usd.parquet';
create temp table capture as
 select 'BCH' as chain,captured::date as source_day,captured::timestamp as capture_utc,'service_menu' as basis,g as game,multiplier,
 minimum_stake_sats as minimum,maximum_stake_sats as maximum,source_url
 from 'history/bch/bch-menu.csv' m join (select distinct g,game as address from 'ledger/BCH-unresolved-events.parquet') l using(address)
 union all
 select 'BTC',coalesce(m.valid_from_utc::date,strptime(regexp_extract(m.note,'Forum display ([0-9-]+)',1),'%Y-%m-%d')::date),
 m.valid_from_utc::timestamp,m.time_basis,g,m.advertised_multiplier::double,m.minimum_stake_sats::bigint,m.maximum_stake_sats::bigint,m.source
 from read_csv('history/register/btc-rules.csv',all_varchar=true) m
 join (select distinct g,game from 'ledger/BTC-events.parquet' where executed) l on l.game=m.betting_address
 where m.component='menu_snapshot';
create temp table source_dollars as select a.chain,a.source_day,a.capture_utc,a.basis,a.game,a.multiplier,
 (f.price/1e12)::decimal(26,12) as usd_per_unit,(a.minimum::hugeint*f.price/1e20)::decimal(26,8) as listed_minimum_usd,
 (a.maximum::hugeint*f.price/1e20)::decimal(26,8) as listed_maximum_usd,a.maximum>0 as positive_display,a.source_url as menu_url
 from capture a left join conversion f on a.chain=f.chain_id and a.source_day=f.day;
select if(count(*)=(select count(*) from capture) and countif(usd_per_unit is null)=0,true,error('Missing capture rate')) from source_dollars;
copy (from source_dollars order by chain desc,source_day,game,menu_url) to 'limits/captured-menus-usd.csv' (header);
