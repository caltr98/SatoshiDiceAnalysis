-- The immediately preceding loss is the bet whose settlement matters.
create temp table pairs as
select r.*,p.txkey as prior_tx,p.spend_key,coalesce(p.spend_key,p.other_key) as settlement,
 p.payout_height,p.p,p.h as previous_height,e.txkey,e.h,e.actor,e.nin
from 'scratch/@C@-raises.parquet' r
join events p on p.id=r.predecessor join events e on e.id=r.token
where p.executed and e.executed and p.actor=e.actor and p.y=0 and e.b>p.b;

select checked(count(*)=(select count(*) from 'scratch/@C@-raises.parquet')
 and countif(h<previous_height or txkey=prior_tx)=0,'predecessor mismatch') from pairs;

create temp table witnesses as
select r.rule,r.whole_key,r.position,r.strict_raise,
 coalesce(r.payout_height<r.h,false) as earlier,
 r.payout_height is null as missing_height,
 coalesce(bool_or(i.parent=r.settlement),false) as direct,
 coalesce(bool_or(o.parent is not null),false) as payout_spent,
 count(i.vin)=min(r.nin) as covered
from pairs r left join ins i on i.tx=r.txkey
left join (from paid where payout>0) o on o.tx=r.prior_tx and i.parent=o.parent and i.vout=o.vout and o.payout=r.p
 and r.spend_key=o.parent
group by r.rule,r.whole_key,r.position,r.strict_raise,r.payout_height,r.h;
select checked(count(*)=(select count(*) from pairs) and countif(payout_spent and not direct)=0,'raise input coverage') from witnesses;
copy (select rule,earlier,direct,payout_spent,missing_height,covered,count(*) as raises,
 count(distinct whole_key) as streaks from witnesses group by all order by all)
 to 'results/@C@-witnesses.csv' (header);
copy (select rule,whole_key,bool_or(strict_raise) as strict_raise,bool_or(earlier) as earlier,
 bool_or(direct) as direct,bool_or(payout_spent) as payout_spent,bool_or(direct or earlier) as supported
 from witnesses group by all) to 'scratch/@C@-timing.parquet' (compression zstd);
