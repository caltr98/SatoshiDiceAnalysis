-- In each destination spend, assign payouts first to the target category,
-- then to fees, then to other outputs for the upper share. Reverse for the lower.
-- A transaction with no target output still affects the net denominator.
create temp table basis as select tx, pv, total-fee available, fee,
 least(pv,available) max_net, greatest(0,pv-fee) min_net from sp join fees using(tx);
create temp table limits as select b.label_name,b.focus,b.lo,b.hi,x.fee,x.max_net,x.min_net,
 least(b.focus,x.available-b.value_cat) max_other,
 greatest(0,b.focus-x.fee-b.value_cat) min_other
 from breakdown b join basis x using(tx) where side_id='destinations' and label_name<>'Transaction fees';
select checked(countif(focus-lo-max_other not between 0 and fee
 or focus-hi-min_other not between 0 and fee or min_other>max_other)=0,
 'infeasible fee assignment') from limits;
create temp table denominators as
select 'destinations' side_id,label_name,
 (select sum(max_net) from basis)+sum(lo+max_other-max_net) lo_base,
 (select sum(min_net) from basis)+sum(hi+min_other-min_net) hi_base
 from limits group by label_name
union all
select 'funding',label_name,(select sum(stake) from us),(select sum(stake) from us)
 from breakdown where side_id='funding' group by label_name;
create temp table by_category as select side_id,label_name,sum(lo) lo,fsum(pr) haircut,sum(hi) hi
 from breakdown where label_name<>'Transaction fees' group by all;
create temp table ratios as select '@chain' as "chain",side_id as "side",
 if(side_id='funding','haircut','haircut_net') as method,label_name as category,
 lo,lo_base,haircut,fsum(haircut) over(partition by side_id) net_basis,hi,hi_base,
 100*lo/lo_base min_pct,100*haircut/net_basis pct,100*hi/hi_base max_pct
 from by_category join denominators using(side_id,label_name);
select checked(count(*)=(select count(*) from by_category) and min(lo_base)>0 and min(hi_base)>0
 and min(min_pct)>=0 and max(max_pct)<=100 and countif(haircut*lo_base/net_basis<lo-1
 or haircut*hi_base/net_basis>hi+1)=0,'ratio limits') from ratios;
copy (select "chain",side,method,category,haircut/100000000 amount,net_basis/100000000 denominator,
 round(pct,8) pct from ratios order by side desc,pct desc) to '@run/@chain_panels.csv' (header);
copy (select "chain",side,category,lo as min_sats,lo_base as min_denominator_sats,haircut as estimated_sats,
 net_basis as estimated_denominator_sats,hi as max_sats,hi_base as max_denominator_sats,min_pct,pct,max_pct
 from ratios order by side desc,pct desc) to '@run/@chain_bounds.csv' (header);
select * from ratios where category like '%SatoshiDice%';
