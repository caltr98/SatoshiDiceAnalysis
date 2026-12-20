create view p as from 'audit/history/chain/bch-payment-proof.parquet';create view base as from 'cash/base.parquet';create view pay as from 'cash/payments.parquet';create view missing as select p.*,b.sender,b.actor from p join base b using (bet_txid,bet_vout) where p.status in ('no_usable_payee','claimed_transaction_not_in_extract');
copy (
select m.bet_txid,m.bet_vout,m.game_id,m.status,m.block_height,m.spend_hash,m.spend_height,m.candidate_txid,
       m.sender,m.player_cashaddr,m.claimed_total_sats,p.tx,p.vout,p.h paid_h,p.sats,p.payer,
       p.tx=m.candidate_txid named_tx,p.tx=m.spend_hash ordinary_spend,
       p.receiver=m.sender and p.sats=m.claimed_total_sats exact,
       p.multi_bet_txid is not null already_multi,
       d.tx is not null already_single
from (select *,candidate_txid inspect_tx from missing union all select *,spend_hash inspect_tx from missing where spend_hash is distinct from candidate_txid) m left join pay p on p.tx=m.inspect_tx
left join 'cash/direct.parquet' d on p.tx=d.tx and p.vout=d.vout and not d.reserved
where (p.receiver=m.sender or p.tx is null)
) to 'cash/withheld41.parquet' (format parquet,compression zstd);
copy (
with identities as (
 select bet_txid,bet_vout,game_id,status,block_height,spend_hash,spend_height,candidate_txid,sender,claimed_total_sats,
  countif(named_tx and exact) exact_nominated,
  countif(ordinary_spend and exact) exact_spend,countif(exact) exact_outpoints,
  countif(exact and (already_multi or already_single)) already_claimed
 from 'cash/withheld41.parquet' group by all
)
select m.bet_txid,m.bet_vout,m.game_id,m.status,m.block_height,m.spend_hash,m.spend_height,m.candidate_txid,m.sender,m.claimed_total_sats,
 coalesce(a.exact_nominated,0) exact_nominated,coalesce(a.exact_spend,0) exact_spend,
 coalesce(a.exact_outpoints,0) exact_outpoints,coalesce(a.already_claimed,0) already_claimed
from missing m left join identities a using(bet_txid,bet_vout)
) to 'history/BCH-C23-withheld.csv' (header);
select checked(count(*)=41,'all unresolved positive multi claims') from 'history/BCH-C23-withheld.csv';
