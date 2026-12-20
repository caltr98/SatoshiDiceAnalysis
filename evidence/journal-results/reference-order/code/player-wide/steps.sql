-- Outcome disagreement interrupts the two progressions, never Flat Betting.
-- The native scanner checks the outcome separately for each rule.
select token::bigint,coalesce(b,0)::bigint,coalesce(n,0)::bigint,coalesce(d,0)::bigint,
 coalesce(y,-1)::bigint,(reason in ('eligible','mixed_or_unknown_outcome'))::bigint,
 actor::bigint,game::bigint
from '@INPUT@.parquet' order by actor,game,seq;
