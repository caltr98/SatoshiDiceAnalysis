-- C7, C12 through C22. Existing operator results identify outcomes separately
-- from the evidence that a settlement belonged to the game.
create temp table unresolved_links as
select m.bet_txid,m.bet_vout,count(*) alternatives
from 'cash/separate-matches.parquet' m
anti join 'cash/separate.parquet' s on m.tx=s.sep_txid and m.vout=s.sep_vout
where not m.verified and not m.multi and m.treasury_payer and (not m.other_spend or m.unique_open) and not m.recorded
group by 1,2;
create temp table uncertain_reimbursement as
select bet_txid, bet_vout from 'audit/history/qa/bch-repayment-links.csv'
where support='chain_candidate_no_cached_id';
create temp table single_basis as
select a.*,coalesce(u.alternatives,0) as alternatives,r.bet_txid is not null candidate_repayment,
 (a.recorded or a.disposition='accepted') is_game,
 (a.disposition='exclude_below_documented_minimum' or a.cached_status='reported_error') rejected,
 (not a.recorded and not a.sep and (a.unresolved_prior or a.was_multi_payment
      or alternatives>0)) as uncertain,
 (a.covered and a.deposits=1 and a.n_after=1 and a.after_amount>a.d) isolated_gain,
 (a.by_player or a.key_unique or a.group_balances) as corroborated,
 (a.covered and (a.after_amount=0 or a.group_balances)) as no_direct_win,
 (a.cached_status='amount_conflict') as bad_bet_field,
 (isolated_gain and a.after_amount<a.submitted_win and not a.recorded) as below_menu
from reviewed a left join unresolved_links u using(bet_txid,bet_vout)
left join uncertain_reimbursement r using(bet_txid,bet_vout);

create temp table single_labels as
select *,
 case when recorded then operator_win
      when not is_game then null
      when sep then true
      when uncertain then null
      when ledger_win and (corroborated or isolated_gain) then true
      when not ledger_win and no_direct_win then false
 end as outcome,
 case when recorded then played_sats
      when not is_game or candidate_repayment or bad_bet_field or below_menu then null
      else d end as actual_stake,
 case when not is_game then null
      when sep then sep_sats
      when outcome is null or missing_payment or tx is null then null
      when recorded and claimed_total_sats=0 and (no_direct_win or group_balances) then 0
      when recorded and corroborated then claimed_total_sats
      when not recorded and ledger_win and isolated_gain then after_amount
      when not recorded and corroborated then stated_sats
      when not recorded and no_direct_win then 0
 end as combined,
 case when outcome is null or actual_stake is null then null
      when not outcome then 0
      when combined>=standard_win then standard_win
 end as ordinary,
 case when recorded then excess_returned_sats when actual_stake=d then 0 end as immediate,
 case when combined is not null and ordinary is not null and immediate is not null
      then combined-ordinary-immediate end as other,
 case when sep then sep_vout
      when combined>0 and by_player then receiver_vout
      when combined>0 and key_unique then amount_vout
      when combined>0 and isolated_gain then first_vout end as assigned_vout
from single_basis;

copy (
select bet_txid,bet_vout, is_game executed,not rejected as barrier,
   outcome as y,actual_stake as b,ordinary as p,immediate as f,
   if(candidate_repayment,null,combined) as combined_sats,other as unexplained_sats,
   tx settlement_txid,sep_txid,sep_height,sep as separate_verified,coalesce(sep_operator,false) as sep_operator,
   assigned_vout as payment_vout, alternatives,was_multi_payment,
   candidate_repayment,coalesce(group_balances,false) as group_balances,coalesce(diverted,0)::bigint as multi_reserved_sats,
   case when sep_operator then 'operator_link' when sep then 'unique_treasury'
        when unresolved_prior then 'unresolved_prior'
        when alternatives>0 then 'competing_treasury'
        else 'none' end as separate_status,
   case when recorded then 'operator_single'
        when rejected then 'rejected'
        when not is_game then 'unresolved_single'
        when sep then 'confirmed_separate'
        when was_multi_payment then 'old_win_belongs_to_multi'
        when uncertain then 'unresolved_separate'
        when outcome is null then 'unresolved_batch'
        when outcome then 'blockchain_win'
        else 'blockchain_loss' end as status,
   case when rejected then 'rejected'
        when not is_game then 'unresolved_deposit'
        when sep then if(sep_operator,'operator_separate','treasury_separate')
        when was_multi_payment then 'reserved_for_multi'
        when uncertain then 'unresolved_separate'
        when missing_payment then 'unsupported_operator_payment'
        when tx is null then 'unspent_operator_loss'
        when bad_bet_field then 'inconsistent_reported_stake'
        when candidate_repayment then 'possible_unassigned_reimbursement'
        when below_menu then 'below_schedule_win'
        when combined is null then 'unresolved_transfer'
        when other>0 then if(recorded,'operator_extra','above_schedule')
        when combined=0 then 'no_player_payment'
        when by_player then 'direct_player_outpoint'
        when key_unique then 'direct_actor_outpoint'
        when group_balances then 'reconciled_group_total'
        else 'unresolved' end as money_status
from single_labels
) to 'cash/single-labels.parquet' (format parquet,compression zstd);
select checked(count(*)=1748141 and countif(recorded and outcome is distinct from operator_win)=0
and countif(combined<0 or other<0 or ordinary<0)=0
and countif(sep and (sep_sats<>standard_win or assigned_vout is null))=0,
'single-target evidence') from single_labels;
