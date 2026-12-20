-- Independent audit for the two service categories from the original point mappings.
create temp table recycled_inputs as select i.tx,sum(i.sats) total,coalesce(sum(p.payout),0) recycled
 from ins i left join recycled p using(parent,vout) group by i.tx;
create temp table funding_audit as select fsum(stake::hugeint*recycled/total) amount,
 sum(least(stake,recycled)) upper_s,sum(greatest(0,stake-(total-recycled))) lower_s
 from recycled_inputs join us using(tx) where stake is not null;
select checked(abs(amount-haircut)<1 and upper_s=hi and lower_s=lo,'funding from exact outpoints')
 from funding_audit cross join ratios where category='Earlier SatoshiDice payouts';
create temp table direct as select s.tx,sum(p.payout) pv,min(n.actor) owner_id
 from spent s join paid p using(parent,vout) join allnodes n using(addr) group by s.tx;
create temp table targets as select o.tx,sum(o.sats) outputs,
 sum(if(service_name='satoshidicecom' and not banned and not conflicted and owner_id<>n.actor,o.sats,0)) cat
 from vout o join allnodes n using(addr) left join meta m using(actor) join direct using(tx) group by o.tx;
create temp table direct_calc as select pv,total,cat,outputs,total-outputs fee,
 greatest(0,pv-(total-cat)) minimum,least(pv,cat) maximum,
 least(fee,pv-maximum) fee_for_max,greatest(0,pv-minimum-(outputs-cat)) fee_for_min
 from targets join direct using(tx) join (select tx,sum(sats) total from vin group by tx) using(tx);
select checked(count(*)=(select count(*) from sp) and min(fee_for_min)>=0 and min(fee_for_max)>=0
 and min(fee-fee_for_min)>=0 and min(fee-fee_for_max)>=0,'feasible fee assignment') from direct_calc;
create temp table service_audit as select sum(minimum) lo_num,sum(pv-fee_for_min) lo_den,
 sum(maximum) hi_num,sum(pv-fee_for_max) hi_den,fsum(pv*cat/total) amount,fsum(pv*outputs/total) net_amount
 from direct_calc;
select checked(lo_num=lo and hi_num=hi and lo_den=lo_base and hi_den=hi_base and abs(haircut-amount)<1
 and abs(net_basis-net_amount)<1,'destination net bounds, independent calculation')
 from service_audit cross join ratios where category='SatoshiDice';
