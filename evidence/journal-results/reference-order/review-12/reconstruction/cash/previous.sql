-- The old outpoint extract ends at 961239. Project payment destinations into the approved 980113 graph.
create temp table old_dest as
select substr(payout_tx_key,10) tx, payout_vout as vout, block_height h, value_sats as sats, destination_cluster_id::integer as july_cluster_id
from '../../../../work/utxo-provenance-v1/bch-extract/facts/payout-outputs.parquet';
create temp table unique_dest as
select distinct july_cluster_id from old_dest;
create temp table remapped as
select july_cluster_id,updated_cluster_id as actor from 'input/july-cluster-crosswalk.parquet' semi join unique_dest using(july_cluster_id);
copy (select tx,vout,h,sats,actor from old_dest left join remapped using(july_cluster_id))
to 'cash/remapped.parquet' (format parquet,compression zstd);
select count(*) records, count(distinct(tx,vout)) keys, countif(actor is null) unknown_owner
from 'cash/remapped.parquet';
