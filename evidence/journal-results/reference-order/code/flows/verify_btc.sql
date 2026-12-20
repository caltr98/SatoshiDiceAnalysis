create view us as from '../previous/figure4/BTC_users.parquet';
create view ins as from '../previous/figure4/BTC_inputs.parquet';
create view src as from '../previous/figure4/BTC_sources.parquet';
create view meta as from '../previous/figure4/meta.parquet';
create view original as from '../previous/figure4/BTC_paid.parquet';
create view spent as from '../previous/figure4/BTC_spend.parquet';
create view allnodes as from '../previous/figure4/alternatives/BTC_nodes.parquet';
create view vin as from '../previous/figure4/alternatives/BTC_in.parquet';
create view vout as from '../previous/figure4/alternatives/BTC_out.parquet';
create view paid as from original;
create view recycled as select parent,vout,payout,physical from paid;
create view sp as from '../previous/figure4/alternatives/BTC_spenders.parquet';
create view ratios as select category,min_sats lo,min_denominator_sats lo_base,
 estimated_sats haircut,estimated_denominator_sats net_basis,max_sats hi,max_denominator_sats hi_base
 from 'revised/BTC_bounds.csv';
