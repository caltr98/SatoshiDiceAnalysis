-- Run after payments. The event ID identifies one betting output on this chain.
-- Count each progression independently and leave streak boundaries unchanged.
create temp table assigned as
select rule, id from '@C@-outpoints.parquet' where not side;

create temp table bets as
select a.rule, a.id, e.net::hugeint * e.price as amount, e.b::hugeint * e.price as volume
from assigned a join '../ledger/@C@-events.parquet' e using (id) where e.executed;

select checked(count(*) = (select count(*) from assigned)
    and count(*) = count(distinct (rule, id))
    and count(*) = count(amount) and count(*) = count(volume) and min(volume) > 0,
    'Missing or duplicate bets in Flat Betting comparison') from bets;

create temp table parts as
select a.rule, f.id is not null as shared_flat, count(*) as bets,
       sum(a.amount) as gain, sum(a.volume) as wagered
from bets a left join (select id from assigned where rule = 1) f using (id)
where a.rule in (2, 3) group by all;

-- Reconcile integer price products before converting them to USD.
with totals as (
    select rule, sum(bets) as n, sum(gain) as g, sum(wagered) as w from parts group by rule
), kept as (
    select rule, sum(wagers) as n, sum(priced_net) as g, sum(priced_stake) as w
    from '@C@-kept.parquet' where rule in (2, 3) group by rule
)
select checked(count(*) = 2, 'Progression totals disagree')
from totals join kept using (rule, n, g, w);

select checked(count(*) = 1, 'Martingale overlap disagrees with payments')
from parts t join '@C@-overlap.csv' m on m.bets = t.bets and round(t.gain / 1e20, 2) = round(m.shared, 2)
where t.rule = 2 and t.shared_flat;

-- Independently recover the nonshared outputs from the original step memberships.
-- The akey transaction token identifies every player-wide step, including Flat.
with members as (
    select rule, token from '@C@-members.parquet' where gaps = 0
), remaining as (
    select m.rule, t.id from '@C@-tokens.parquet' t
    anti join (select token from members where rule = 1) f on f.token = t.akey
    join members m on m.token = t.akey where m.rule in (2, 3)
), independent as (
    select rule, count(*) as bets, count(distinct (e.bet_txid, e.bet_vout)) as distinct_bets,
           sum(e.net::hugeint * e.price) as gain, sum(e.b::hugeint * e.price) as wagered
    from remaining join '../ledger/@C@-events.parquet' e using (id) group by rule
)
select checked(count(*) = 2, 'Independent bet-level exclusion disagrees')
from parts join independent using (rule, bets, gain, wagered)
where not shared_flat and bets = distinct_bets;

copy (
    select rule, shared_flat, bets, wagered / 1e20 as turnover_usd,
           gain / 1e20 as net_usd, 100.0 * gain / wagered as return_pct
    from parts order by rule, shared_flat desc
) to '@C@-flat-overlap.csv' (header);
