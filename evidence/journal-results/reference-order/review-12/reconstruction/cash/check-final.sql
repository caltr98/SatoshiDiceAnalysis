create view final_bch as from 'cash/BCH-candidate.parquet';
create view pay as from 'cash/payments.parquet';
select checked(countif(vout is null or tx is null or h is null or amount<=0 or onchain is distinct from amount or assignments<>1)=0,
 'every credited receipt, reimbursement and named award has a unique physical output')
from 'cash/outputs.parquet';
select checked(countif(a>0 and (prize_vout is null or a_day is null))=0
 and countif(r>0 and (reimbursement_vout is null or r_day is null))=0
 and countif(combined_sats>0 and payment_vout is null and not group_balances)=0
 and countif(heuristic_txid is not null and not separate_verified and not recorded and y is not null)=0
 and countif(was_multi_payment and not separate_verified and y is not null)=0,
 'payment components must be linked, uncorroborated labels unforced')
from final_bch;
select checked(countif(recorded and unexplained_sats>0)=31
 and countif(recorded and unexplained_sats>0 and (m_num<>105 or effective_threshold<>60541
       or regular_payout_sats<=p or combined_sats-p-f<>unexplained_sats))=0,
 'all 31 reported regular payment anomalies are outside ordinary gambling returns')
from (select *,reported_regular_sats as regular_payout_sats from final_bch);
select checked(count(*)=0,'all old and subsequently confirmed single-target settlements have physical transaction coverage')
from (select settlement_txid as tx from final_bch where not multi and executed and settlement_txid is not null) a
anti join (select distinct tx from pay where raw_receipt) b using(tx);
select checked(count(*)=0,'every matching settlement transaction has a full raw copy')
from pay where previous_receipt and not raw_receipt;
select checked(count(*)=0,'all supported positive transfers are paid to the indicated actor or original claimant')
from final_bch x left join pay p on x.payout_txid=p.tx and x.payment_vout=p.vout
where x.payment_vout is not null and not x.multi and
   (x.actor is distinct from p.actor or x.combined_sats is distinct from p.sats);
select count(*) games,count(y) outcomes,count(net) results from final_bch where executed;
