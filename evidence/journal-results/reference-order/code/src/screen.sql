create temp table unknown as
select b.bet_txid,b.bet_vout,b.sender,b.actor,b.d,b.submitted_win,b.evidence_status,b.m_num,b.m_den,b.operator_error,z.spend_hash,z.spend_height,z.prev_sats,z.assigned_inputs
from 'cash/base.parquet' b join '../sd-history-rebuild-980113/audit/history/chain/bch-physical-inputs.parquet' z using(bet_txid,bet_vout)
where multi and not recorded;
create temp table outs as
with selected as (select spend_hash,unnest(paid) u from '../sd-history-rebuild-980113/audit/history/chain/bch-*-paid.parquet' semi join unknown using(spend_hash))
select spend_hash,u.vout vout,u.sats sats,u.recipients[1] receiver,len(u.recipients) n from selected;
create temp table pairs as select u.*,vout,sats,n from unknown u join outs using(spend_hash) where receiver=sender and sats>0;
create temp table claims as select payout_txid spend_hash,payment_vout vout, multi, status, p from 'previous/ledger/BCH.parquet' where payment_vout is not null;

select checked(count(*)=142414 and count(distinct (bet_txid,bet_vout))=142414 and bool_and(d=prev_sats),'raw bet evidence') from unknown;
select checked(count(*)=count(distinct(spend_hash,vout)),'output evidence') from outs;
copy (select pairs.*, status prior_claim from pairs left join claims using(spend_hash,vout)) to 'payments/candidates.parquet' (compression zstd);
copy unknown to 'payments/questions.parquet' (compression zstd);
copy outs to 'payments/receipts.parquet' (compression zstd);
select evidence_status,assigned_inputs=1 single_input,coalesce(status,'unclaimed'),count(*) as cases,countif(sats=submitted_win),count(distinct (spend_hash,vout)),countif(n<>1), sum(d),sum(sats) from pairs left join claims using(spend_hash,vout) group by all order by 4 desc;
select count(*) cases,count(distinct (spend_hash,vout)),countif(n=1), countif(assigned_inputs=1) from pairs anti join claims using(spend_hash,vout) where sats=submitted_win;
select evidence_status,operator_error, count(*) as cases, count(distinct (spend_hash,vout)),countif(sats=submitted_win),countif(n<>1),min(d),max(d) from pairs anti join claims using(spend_hash,vout) group by all;
select count(*) as cases,count(distinct(pairs.spend_hash,pairs.vout)) from pairs join 'cash/withheld41.parquet' w on w.tx=pairs.spend_hash and w.vout=pairs.vout where w.exact;
