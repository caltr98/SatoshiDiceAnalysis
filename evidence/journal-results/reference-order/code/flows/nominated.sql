create temp table names as
select candidate_txid tx, 'missing' kind from '../../sd-history-rebuild-980113/history/BCH-C23-withheld.csv' where exact_outpoints=0
union
select b.payout_txid_claim tx, 'distinct' kind from '../payments/review.parquet' r
 join '../previous/ledger/BCH.parquet' b using(bet_txid,bet_vout)
 where r.kind='unknown' and b.operator_win and b.payout_txid_claim<>r.tx and r.sats=r.submitted_win;
select kind,count(*),min(length(tx)),max(length(tx)) from names group by kind;
copy names to 'nominated_key.parquet' (compression zstd);
