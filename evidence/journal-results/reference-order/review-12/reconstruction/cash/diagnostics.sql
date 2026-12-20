copy (
select disposition,cached_status,operator_win,ledger_win,sep,missing_payment,unresolved_prior,was_multi_payment,
   deposits>1 shared,covered,group_balances,by_player,key_unique,
   after_amount>0 positive,after_amount>stated_sats above,after_amount<stated_sats below,
   count(*) n,countif(diverted>0) multi_claimant,sum(d) d_sats,sum(played_sats) played,sum(legacy_net) old_result
from reviewed group by all order by all
) to 'qa/BCH-review.csv' (header);
copy (
select bet_txid,bet_vout,game_id,recorded,operator_win,ledger_win,disposition,cached_status,tx,actor,h,d,stated_sats,proposed,
  actor_sats,after_amount,diverted,n_after,covered,group_balances,by_player,key_unique,missing_payment,sep
from reviewed
where recorded and not coalesce(group_balances,false) and (coalesce(stated_sats,0)>0 or after_amount>0 or missing_payment)
) to 'qa/BCH-operator-payments-review.csv' (header);
select count(*) records,countif(not covered) unmatched,countif(sep) separate_payments,countif(was_multi_payment) crossed,
 countif(missing_payment) missing_transfer from reviewed;
