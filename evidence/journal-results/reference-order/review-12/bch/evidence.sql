-- Separate from the blind predictions. Audit the inputs that the historical classifier
-- actually used, including the treasury label and competing claims in pooled settlements.
set threads=2;
set memory_limit='4GB';
set preserve_insertion_order=false;
create view ledger as from '../../bet-matching/ledger/BCH.parquet';
create view groups_at_spend as from '../../sd-history-rebuild-980113/cash/group-totals.parquet';
create view labels as from '../../sd-history-rebuild-980113/cash/single-labels.parquet';
create view legacy as from '../../sd-history-rebuild-980113/input/bch-legacy-wager-candidates.parquet';
create temp table evidence as
select l.bet_txid,l.bet_vout,l.d,l.b,l.money_status,l.batch_size,
 c.spender_count=1 and c.settlement_output_count>0 and c.settlement_block_height between l.h and 980113 as spent,
 c.payout_txid=l.settlement_txid as same_spend,g.deposits,g.legacy,g.after_amount,g.diverted,g.covered,
 l.disposition='accepted' and not l.ledger_win as previous_loss,
 s.group_balances,s.alternatives,s.was_multi_payment,l.separate_status,s.y as original_y
from ledger l join labels s using(bet_txid,bet_vout)
join legacy c using(bet_txid,bet_vout)
join groups_at_spend g on l.settlement_txid=g.tx and l.actor=g.actor
where l.status='blockchain_loss' and not l.recorded and not l.multi;
select if(count(*)=1084670 and count(distinct bet_txid)=count(*) and countif(
 (spent and same_spend and previous_loss and covered and (after_amount=0 or group_balances)
 and alternatives=0 and not was_multi_payment and separate_status='none' and not original_y) is not true)=0,
 true,error('inferred loss not supported by the specified tests')) from evidence;
copy (select deposits>1 shared_spend,legacy=0 zero_wallet_return,after_amount=0 zero_remaining,
 diverted>0 reserved_multi,group_balances,money_status,count(*) outputs,count(b) known_stakes
 from evidence group by all order by all) to 'results/loss-evidence.csv' (header);

create view links as from '../../sd-history-rebuild-980113/cash/separate-matches.parquet';
create view payments as from '../../sd-history-rebuild-980113/cash/payments.parquet';
create temp table matched as
select s.delay,s.recorded,s.treasury_payer,s.from_ordinary,s.other_spend,s.op_identified,
 s.deposits,s.payments,s.other_wins,s.expected,s.sats,
 p.raw_receipt and p.receiver=s.sender and p.sats=s.expected and p.h=s.paid_h
 and l.payout_txid=s.tx and l.payment_vout=s.vout and l.p=s.sats as agrees
from links s join ledger l using(bet_txid,bet_vout)
join payments p on s.tx=p.tx and s.vout=p.vout where s.verified;
-- The single-output resolver excludes operator-labelled multi-output games.
select if(count(*)=(select countif(separate_verified and not multi) from ledger)
 and countif(agrees is not true)=0 and countif(not recorded and
 (deposits<>1 or payments<>1 or other_wins<>0 or not (treasury_payer or from_ordinary)))=0,
 true,error('check separate links')) from matched;
select if(count(*)=1 and countif(l.recorded and l.sep_operator and p.sats=l.p and
 p.receiver=l.sender and p.h=l.payout_height and p.raw_receipt)=1,
 true,error('check the separate multi-output award')) from ledger l
left join payments p on p.tx=l.payout_txid and p.vout=l.payment_vout
where l.multi and l.separate_verified;
copy (select delay,recorded,treasury_payer,from_ordinary,other_spend,op_identified,
 deposits,payments,other_wins,count(*) games,countif(agrees) confirmed_outputs
 from matched group by all order by all) to 'results/separate-evidence.csv' (header);
select * from 'results/loss-evidence.csv';
