create temp table candidates as
select spend_hash parent,vout,spend_height paid_h,sats from '../payments/candidates.parquet' where prior_claim is null
union select tx,vout,paid_h,sats from '../cash/withheld41.parquet' where exact
union select candidate_txid,null,null,claimed_total_sats from '../../sd-history-rebuild-980113/history/BCH-C23-withheld.csv' where exact_outpoints=0;
select count(*),count(parent),count(distinct parent),count(vout),count(distinct(parent,vout)),min(paid_h),max(paid_h),sum(sats) from candidates;
select count(*),count(distinct bet_txid),count(distinct(bet_txid,bet_vout)),count(distinct(spend_hash,vout)) from '../payments/candidates.parquet' where prior_claim is null;
select count(*) from candidates semi join '../previous/figure4/BCH_paid.parquet' using(parent,vout);
select count(*) from candidates semi join '../previous/figure4/BCH_inputs.parquet' using(parent,vout,sats);
select count(*) from candidates semi join '../previous/figure4/alternatives/BCH_in.parquet' using(parent,vout,sats);
select count(*) from candidates semi join '../previous/figure4/cspent*.parquet' using(parent,vout,sats);
select count(*) from candidates semi join '../previous/figure4/ctarget*.parquet' on parent=tx;
select count(*) from candidates semi join '../../../../utxo-provenance-v1/bch-extract/facts/payout-spends.parquet' on parent=payout_tx_key and payout_vout=vout;
select count(*) from candidates semi join '../previous/order/BCH-funds.parquet' using(parent,vout);
select count(*) from (select distinct bet_txid from '../payments/candidates.parquet' where prior_claim is null) anti join '../previous/figure4/BCH_users.parquet' on bet_txid=tx;
copy candidates to 'candidates.parquet' (compression zstd);
