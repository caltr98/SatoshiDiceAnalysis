create temp table reference as select side_id as "side",label_name as category,sum(min_sats) lo_ref,
 fsum(haircut_sats) amount_ref,sum(max_sats) hi_ref
 from '../previous/figure4/alternatives/@chain_estimates.csv'
 where label_name<>'Transaction fees' group by all;
select checked(countif(haircut is null or amount_ref is null or abs(haircut-amount_ref)>=1 or
 lo<>lo_ref or hi<>hi_ref)=0,'published categories, amounts or endpoints'),count(*),max(abs(haircut-amount_ref))
 from ratios full join reference using(side,category);
select checked(t.bets=c.bets and t.betting_transactions=c.wager_transactions and t.known_stakes=c.known_stakes
 and t.stake_sats=c.stake_sats and t.inputs=c.inputs and t.payments=c.distinct_payment_outputs
 and t.payment_sats=c.payment_sats,'published inputs')
 from '@run/@chain_controls.csv' t cross join '../previous/figure4/@chain_controls.csv' c;
