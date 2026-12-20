-- A recorded multi loss paid zero. A return to a player's address in the same spender can belong to
-- another recorded game or to a separate single wager. Retain anything still unexplained as a flag.
create view multi as from 'audit/history/chain/bch-payment-proof.parquet';
create view base as from 'cash/base.parquet';
create view direct as select * from 'cash/direct.parquet' where not reserved;
create temp table zeros as
select m.bet_txid,m.bet_vout,m.game_id,m.player_cashaddr,m.candidate_txid,m.returned_to_player,m.sum_claimed,
     m.outputs_to_player,m.positive_claims,b.actor,b.sender=m.player_cashaddr as matches_sender
from multi m join base b using(bet_txid,bet_vout)
where m.status='zero_with_other_return';
copy (
with possible as (
 select z.bet_txid,z.bet_vout,count(*) n,sum(d.sats) allocated,countif(z.player_cashaddr=d.receiver) as same_payee
 from zeros z join direct d on d.tx=z.candidate_txid and d.actor=z.actor
 where z.sum_claimed<>z.returned_to_player group by 1,2
)
select z.*, p.n,p.allocated,p.same_payee,
case when z.returned_to_player=z.sum_claimed then 'other_reported_games'
     when z.returned_to_player=z.sum_claimed+p.allocated then 'other_single_wallet_spend'
     else 'unassigned_return_to_player' end as reason
from zeros z left join possible p using(bet_txid,bet_vout)
) to 'cash/zero-others.parquet' (format parquet,compression zstd);
copy (
select reason,count(*) cases,count(distinct candidate_txid) txs,countif(matches_sender) first_input_payee, countif(same_payee>0) first_input_direct
from 'cash/zero-others.parquet' group by all order by all
) to 'qa/BCH-zero-with-return.csv' (header);
select checked(count(*)=53545 and countif(matches_sender is distinct from true)=0,'zero with other return payees') from zeros;
