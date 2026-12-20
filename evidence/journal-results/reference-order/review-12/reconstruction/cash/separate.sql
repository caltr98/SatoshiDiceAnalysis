-- Match all available raw transfer outputs without an elapsed-time threshold.
-- Direct, multi, reimbursement and prize outpoints cannot be allocated again.
create view base as from 'cash/base.parquet';
create view pay as from 'cash/payments.parquet';
create view direct as from 'cash/direct.parquet';
create view grouped as from 'cash/group-totals.parquet';
create view legacy as from 'cash/legacy.parquet';
create temp table treasury as
select payer,count(distinct payout_txid) examples from legacy
where recorded and payout_txid=payout_txid_claim and sender=address and value_sats=payout_sats group by payer;
select checked(count(*)=1 and min(examples)=3,'three individually verified treasury payments') from treasury;
create temp table reserved as
select tx,vout from direct
union select tx,vout from 'cash/multi-proof.parquet'
union select tx,vout from 'cash/withheld41.parquet' where exact
union select reimbursement_txid,reimbursement_vout from base where reimbursement_txid is not null
union select p.tx,p.vout from pay p join base b on b.prize_txid=p.tx and b.prize_sats=p.sats;
create temp table candidate as
select p.tx,p.h as paid_h,p.vout,p.payer,p.receiver,p.sats,p.parent,p.parent_vout,p.nin,
       t.payer is not null treasury_payer
from pay p semi join 'cash/payers.parquet' h using(payer)
left join treasury t using(payer)
anti join reserved r using(tx,vout)
where p.raw_receipt and p.sats>0 and p.receiver<>p.payer and p.direct_owner is not null;
create temp table open_bets as
select b.bet_txid,b.bet_vout,b.sender,b.h,b.multi,b.recorded,b.disposition,b.game_id,
       b.settlement_txid,b.payout_txid_claim,b.heuristic_txid,b.heuristic_vout,b.ledger_win,b.operator_win,
       if(b.recorded,b.claimed_total_sats,b.submitted_win) expected
from base b left join grouped g on g.actor=b.actor and g.tx=b.settlement_txid
where (b.recorded and b.operator_win and b.claimed_total_sats>0
   and (b.payout_txid_claim is null or b.payout_txid_claim is distinct from b.settlement_txid)
   and not b.multi)
or (not b.recorded and b.disposition not in ('exclude_below_documented_minimum','exclude_user_confirmed_exception')
   and (b.ledger_win is not true or b.heuristic_txid is not null or g.diverted>0));
create temp table raw_matches as
select b.*,p.* exclude(receiver),p.paid_h-b.h delay,
       p.tx=b.payout_txid_claim operator_nominated,p.tx=b.heuristic_txid and p.vout=b.heuristic_vout prior_link,
       p.parent=b.settlement_txid from_ordinary,
       p.tx in (select distinct settlement_txid from base where settlement_txid is not null union
            select spend_hash from 'audit/history/chain/bch-physical-inputs.parquet' where spend_hash is not null) other_spend
from candidate p join open_bets b on p.receiver=b.sender and p.sats=b.expected and p.paid_h>=b.h
where p.tx<>b.bet_txid and p.tx is distinct from b.settlement_txid
and (not b.recorded or b.payout_txid_claim is null or b.payout_txid_claim=p.tx);
create temp table matching as
select *,count(*) over(partition by tx,vout) deposits,count(*) over(partition by bet_txid,bet_vout) payments,
 countif(operator_nominated) over(partition by tx,vout) documented
from raw_matches;
-- A previously paid game at the same address can also account for an exact match.
-- In particular, some games have both an individual spend and a later nominated payment.
create temp table payable as
select *,coalesce((operator_nominated and recorded and not multi and documented=1),false) op_identified,
     coalesce((deposits=1 and payments=1 and not multi and disposition='accepted'
          and (treasury_payer or from_ordinary)),false) unique_open
from matching;
create temp table already_paid as
select m.bet_txid,m.bet_vout,m.tx,m.vout,count(*) other_wins,
       countif(b.recorded and b.operator_win) named_wins,countif(b.h=m.h) same_height
from payable m join base b on b.sender=m.sender and b.standard_win=m.sats and b.h<=m.paid_h
  and (b.bet_txid,b.bet_vout)<>(m.bet_txid,m.bet_vout)
left join grouped g on b.actor=g.actor and b.settlement_txid=g.tx
where (m.unique_open or m.op_identified) and
    ((b.ledger_win and b.heuristic_txid is null and coalesce(g.diverted,0)=0)
        or (b.recorded and b.operator_win))
group by all;
copy (
select m.*,coalesce(p.other_wins,0) other_wins,coalesce(p.named_wins,0) named_wins,
 m.op_identified or (m.unique_open and p.other_wins is null) as verified
from payable m left join already_paid p using(bet_txid,bet_vout,tx,vout)
) to 'cash/separate-matches.parquet' (format parquet,compression zstd);
create view matches as from 'cash/separate-matches.parquet';
copy (
select bet_txid,bet_vout,tx as sep_txid,vout as sep_vout,sats as sep_sats,paid_h as sep_height,payer as sep_payer,
       coalesce(operator_nominated,false) sep_operator,coalesce(prior_link,false) sep_heuristic, delay,from_ordinary,other_spend
from matches where verified
) to 'cash/separate.parquet' (format parquet,compression zstd);
copy (
select verified,other_wins>0 possible_duplicate,coalesce(operator_nominated,false) named,coalesce(prior_link,false) prior_match,multi,
 treasury_payer,other_spend,coalesce(from_ordinary,false) traced_to_settlement, deposits=1 one_bet,payments=1 one_payment,
 count(*) pairs,count(distinct (tx,vout)) outputs,count(distinct (bet_txid,bet_vout)) wagers,min(delay) min_delay,
 max(delay) max_delay, sum(sats) filter(verified) assigned
from matches group by all order by all
) to 'qa/BCH-separate-evidence.csv' (header);
copy (
select b.heuristic_txid,b.heuristic_vout,b.heuristic_height,b.heuristic_sats,b.bet_txid,b.bet_vout,
       b.game_id,l.payer,l.sender=l.payer self_funded,l.recorded,
       l.payer in (select payer from treasury) treasury_payer,l.payer in (select payer from 'cash/payers.parquet') known_house,
       d.tx is not null prior_direct_overlap,x.tx is not null prior_multi_overlap,m.deposits,m.payments,m.other_wins,m.verified
from base b join legacy l on l.bet_txid=b.bet_txid
left join direct d on d.tx=b.heuristic_txid and d.vout=b.heuristic_vout
left join 'cash/multi-proof.parquet' x on x.tx=b.heuristic_txid and x.vout=b.heuristic_vout
left join matches m on m.bet_txid=b.bet_txid and m.bet_vout=b.bet_vout and m.prior_link
where b.heuristic_txid is not null
) to 'history/BCH-legacy-separates.parquet' (format parquet,compression zstd);
select checked(count(*)=count(distinct(tx,vout)) and count(*)=count(distinct(bet_txid,bet_vout)) and
 countif(game_id=2355 and delay=73 and sats=3150000000 and operator_nominated)=1
 and countif(operator_nominated)>=4 and countif(multi)=0,'verified separate payment identity') from matches where verified;
select count(*) games,min(delay),max(delay),sum(sats) satoshis from matches where verified;
