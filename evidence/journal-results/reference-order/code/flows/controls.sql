create temp table txqa as select side_id,tx,min(focus) amt,sum(lo) floor_amt,sum(hi) ceil_amt,fsum(pr) pr
 from breakdown group by all;
select checked(countif(amt<floor_amt or amt>ceil_amt or abs(pr-amt)>=1)=0,'transaction balance') from txqa;
select checked(abs((select sum(stake) from us)-(select fsum(haircut) from ratios where side='funding'))<1
 and abs((select sum(pv) from sp)-(select fsum(pr) from breakdown where side_id='destinations'))<1,
 'panel conservation');
copy (select '@chain' as "chain", u.*, f.*, p.*, s.*, z.* from
 (select sum(bets) bets,count(*) betting_transactions,sum(known) known_stakes,sum(stake) stake_sats,
 sum(known-priced) additional_stakes,sum(stake)-sum(turnover) additional_sats from us) u cross join
 (select count(*) inputs,countif(physical>payout) recycled_mixed from funding) f cross join
 (select count(*) payments,sum(payout) payment_sats,countif(physical>payout) mixed from paid) p cross join
 (select count(*) spend_transactions,sum(np) spent_outputs,sum(pv) spent_sats from sp) s cross join
 (select fsum(pr) attributed_fees from breakdown where label_name='Transaction fees') z)
 to '@run/@chain_controls.csv' (header);
from '@run/@chain_controls.csv';
