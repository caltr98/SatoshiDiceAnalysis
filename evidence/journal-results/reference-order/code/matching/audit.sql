-- Check that output ties were recorded once, and compare matched membership
-- with the original player-wide selection under exactly the same order.
create temp view decisions as from '@P@-decisions.parquet';
create temp view flags as from '@P@-ties.csv';
create temp table members as select m.*,d.first_raise, d.first_gain
 from '@P@-members.parquet' m join decisions d using(rule,whole_key) where decision='Keep';
select checked(count(*)=count(distinct(rule,actor,seq)),'duplicated tie') from flags;
select checked(count(*)=3 and countif(n<>multiple_maximum or tied<>tied_after_cost)=0,'ambiguity totals')
from (select rule,count(*) as n,countif(status=2) as tied from flags group by rule)
join 'results/@S@-@C@-matches.csv' using(rule);
copy (
with reached as (
 select rule,actor,seq,status,count(*) retained_links from flags join members using(rule,actor,seq)
 where position>1 group by all
)
select rule,count(*) pairs_with_retained_link,countif(status=2) tied_pairs_with_retained_link,
 sum(retained_links) links_in_ambiguous_pairs,sum(if(status=2,retained_links,0)) links_in_tied_pairs
 from reached group by rule order by rule
) to 'results/@S@-@C@-ambiguity.csv' (header);
create temp table old as select m.rule,t.id
 from 'prior/@DIR@/@C@-members.parquet' m join 'prior/strategy/@C@-tokens.parquet' t on m.token=t.akey
 where m.gaps=0;
-- Mark transactions with multiple known odds even if differences in stake
-- took precedence in the old eligibility reason.
create temp table mixed as select actor,seq from '@P@.parquet' group by actor,seq
 having count(distinct(n,d))>1;
create temp table overlap as
select rule,countif(o.id is not null) old_bets,countif(m.id is not null) new_bets,
 countif(o.id is not null and m.id is not null) both_bets,countif(o.id is null) added,countif(m.id is null) removed
from old o full join members m using(rule,id) group by rule;
select checked(count(*)=3 and countif(a.old_bets<>b.bets or a.new_bets<>c.bets
 or a.old_bets<>removed+both_bets or a.new_bets<>added+both_bets)=0,'membership comparison')
from overlap a join 'prior/strategy/@C@-sensitivity.csv' b using(rule)
join 'results/@S@-@C@-summary.csv' c using(rule) where b.scenario='@S@';
copy (from overlap order by rule) to 'results/@S@-@C@-overlap.csv' (header);
copy (
with classified as (
 select m.rule,m.whole_key,m.reason,x.seq is not null as mixed_odds,m.position,f.status
 from members m left join mixed x using(actor,seq) left join flags f using(rule,actor,seq)
)
select rule,count(*) bets,
 countif(mixed_odds) mixed_odds_bets,count(distinct whole_key) filter(mixed_odds) streaks_with_mixed_odds_tx,
 countif(reason='unresolved_execution') verified_bets_in_uncertain_tx,
 count(distinct whole_key) filter(reason='unresolved_execution') streaks_with_uncertain_tx,
 count(distinct whole_key) filter(position>1 and status=2) streaks_with_tied_pair
from classified group by rule order by rule
) to 'results/@S@-@C@-recovery.csv' (header);
-- Independently price all selected outpoints, recompute actual gains and
-- replay the funding requirement and first-passage counts for all targets.
create temp table replay as
with positions as (
 select m.rule,m.whole_key,m.position,e.b,e.net,e.actor,e.price,
 sum(e.net) over w balance,lag(e.b) over w pb,lag(e.y) over w py,first_value(e.b) over w opening
 from members m join 'ledger/@C@-events.parquet' e on m.id=e.id
 where e.executed and e.net is not null and e.b=m.b and e.actor=m.actor and e.bet_vout=m.vout
 window w as(partition by m.rule,m.whole_key order by m.position)
)
select *,max(b+net-balance) over(partition by rule,whole_key order by position) required from positions;
select checked(count(*)=(select count(*) from members),'outpoint count') from replay;
create temp table totals as
with runs as (
 select rule,whole_key,actor,count(*) bets,sum(b::hugeint*price) volume,sum(net::hugeint*price) profit,
 sum(net)>0 ahead,max(balance)>=max(opening) reached,min(position) filter(py=0 and b>pb) raised
 from replay group by all
)
select rule,count(*) streaks,sum(bets) bets,count(distinct actor) players,countif(ahead) as ahead,
 countif(reached) as reached,sum(volume)/1e20 wagered,sum(profit)/1e20 result,
 countif(raised is distinct from d.first_raise or (rule>1 and raised is null)) bad
 from runs join decisions d using(rule,whole_key) group by rule;
select checked(count(*)=3 and countif(t.bad<>0 or round(t.result-s.result,2)<>0
 or round(t.wagered-s.wagered,2)<>0)=0,'outpoint totals')
from totals t join 'results/@S@-@C@-summary.csv' s using(rule,streaks,players,bets,ahead,reached);
-- Each limit imposes a prefix because required is monotone. Compare the
-- maximum affordable gain with each target, independently of first hits.
create temp table maxima as
select rule,whole_key,opening,max(balance) peak,max(balance) filter(required<=opening) at1,
 max(balance) filter(required<=opening*10) at10,max(balance) filter(required<=opening*100) at100,
 max(balance) filter(required<=opening*1000) at1000 from replay group by all;
create macro hit(gain,goal) as gain>0 and gain*1000000000000>=goal::hugeint*opening;
create temp table endpoints as
select rule,scaled,countif(hit(peak,scaled)) reached,countif(hit(at1,scaled)) at1,countif(hit(at10,scaled)) at10,
 countif(hit(at100,scaled)) at100,countif(hit(at1000,scaled)) at1000
 from maxima cross join 'baseline/trajectory-bounds-20261216/@C@/grid.csv' group by rule,scaled;
select checked(count(*)=102,'replayed targets') from endpoints e
join (select *,row_number() over(order by scaled)-1 k from 'baseline/trajectory-bounds-20261216/@C@/grid.csv') g using(scaled)
join 'results/@S@-@C@-targets.csv' t using(rule,k,reached,at1,at10,at100,at1000);
