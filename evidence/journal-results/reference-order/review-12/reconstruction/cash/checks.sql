create view final_bch as from 'cash/BCH-candidate.parquet';
create view receipts as from 'cash/payments.parquet';
create view multi_receipts as from 'cash/multi-proof.parquet';
create view proof as from 'audit/history/chain/bch-payment-proof.parquet';
create temp table claims as
select bet_txid,bet_vout,'ordinary_and_refund' kind,payout_txid tx,payment_vout vout,combined_sats amount,payout_height h
from final_bch where payment_vout is not null
union all select bet_txid,bet_vout,'reimbursement',reimbursement_txid,reimbursement_vout,r,reimbursement_height
from final_bch where r>0
union all select bet_txid,bet_vout,'prize',prize_txid,prize_vout,a,prize_height
from final_bch where a>0;
copy (
select c.*,coalesce(p.sats,m.sats) onchain, p.raw_receipt,p.previous_receipt,
       count(*) over(partition by c.tx,c.vout) assignments
from claims c left join receipts p using(tx,vout)
left join multi_receipts m using(tx,vout)
) to 'cash/outputs.parquet' (format parquet,compression zstd);

select checked(count(*)=4504944 and count(distinct(bet_txid,bet_vout))=4504944 and count(distinct event_id)=4504944
 and countif(recorded)=2638840 and count(distinct game_id) filter(recorded)=2638840
 and countif(multi and executed)=2614389 and countif(multi and not executed)=142414
 and countif(not multi and executed)=1743861+73 and countif(not multi and not barrier)=3177
 and countif(executed and not barrier)=0 and countif(not executed and (y is not null or net is not null or b is not null))=0
 and count(distinct game)=11 and count(distinct era)=4 and min(h) filter(executed)=485147 and max(h)<=980113,
 'BCH outpoint population, actors, menus and unit of observation') from final_bch;
select checked(countif(h=578470 and rule_status='exact_event_override')=85
 and countif(prob_lo<>prob_hi)=2 and countif(prob is null or prob_lo>prob or prob_hi<prob)=0
 and countif(recorded and (y is distinct from operator_win or y is distinct from (roll<effective_threshold)))=0
 and countif(b<=0 or b>d or p<0 or f<0 or a<0 or r<0 or unexplained_sats<0)=0
 and countif(net is distinct from p-b)=0 and countif(y and p<>sched_win)=0 and countif(not y and p<>0)=0
 and countif(b is not null and sched_loss<>0)=0 and countif(sched_win is distinct from b::hugeint*m_num//m_den)=0
 and countif(p is not null and f is not null and combined_sats<>p+f+coalesce(unexplained_sats,0))=0
 and countif(cash_net<>p+f+r+a-d)=0 and countif(observed_net<>cash_net+coalesce(unexplained_sats,0))=0
 and countif(net is null and alt_net is not null)=0 and sum(net)=sum(alt_net),
 'stake, threshold, roll and monetary identities') from final_bch;
select checked(countif(payment_vout is not null and (payout_txid is null or combined_sats is null or combined_sats<=0 or payout_height<h))=0
 and countif(separate_verified and payout_txid is not distinct from settlement_txid)=0
 and countif(separate_verified and (funding_height<payout_height or funding_height<settlement_height))=0
 and countif(multi and executed and y and p is null)=41
 and countif(multi and executed and not y and f>0)=1615
 and countif(multi and executed and payment_vout is not null)=427509
 and countif(a>0)=11 and sum(a)=22000000 and countif(r>0)=1 and sum(r)=2698000000
 and countif(game_id=2355 and y and p=3150000000 and payout_height-h=73 and separate_verified)=1
 and countif(game_id in (424089,424100,493666) and y and p is null)=3
 and countif(game_id=946144 and not y and b=750000000 and d=3448799768 and net=-750000000 and cash_net=-750799768
    and r=2698000000 and r_day=date '2020-06-03' and reimbursement_height=638047 and remaining_sats=799768)=1
 and countif(game_id=982652 and y and b=750000000 and d=2000000000 and p=1125000000 and f=1250000000 and cash_net=375000000)=1
 and countif(candidate_repayment and b is null and r is null and cash_net is null)=1
 and countif(heuristic_txid is not null)=1708,
 'separate, unconfirmed, excess, prize and repayment examples') from final_bch;
select checked(countif(vout is not null and (amount is distinct from onchain or assignments<>1))=0,
 'unique physical payment outpoints across populations and transfer types') from 'cash/outputs.parquet';
select checked(count(*)=0,'both allocations preserve every comparable actor-settlement total') from (
 select actor,settlement_txid from final_bch where alternative_applied
 group by all having sum(net)<>sum(alt_net) or sum(net) is null or sum(alt_net) is null
);
select checked(count(*)=0,'unresolved C23 returns cannot be credited elsewhere')
from 'cash/outputs.parquet' o join 'cash/withheld41.parquet' a using(tx,vout) where a.exact;
select count(*) assignments,countif(vout is null) unlocated from 'cash/outputs.parquet';
