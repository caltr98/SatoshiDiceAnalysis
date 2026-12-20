-- Frozen submitted outpoints, confirmed game claims, and settlement transactions.
copy (
 select payout_txid tx from lc where payout_txid is not null
 union select payout_txid_claim from l where payout_txid_claim is not null
 union select separate_txid from l where separate_txid is not null
 union select prize_txid from l where prize_txid is not null
 union select reimbursement_txid from l where reimbursement_txid is not null
) to 'cash/requested.parquet' (format parquet,compression zstd);
copy (
 select distinct cashaddr payer from 'audit/history/bch/bch-epochs.csv'
 union select distinct payer from 'cash/legacy.parquet' where recorded and payout_txid=payout_txid_claim
) to 'cash/payers.parquet' (format parquet,compression zstd);
select checked(count(*)=12,'eleven known targets plus the payer on three confirmed separate transfers') from 'cash/payers.parquet';
