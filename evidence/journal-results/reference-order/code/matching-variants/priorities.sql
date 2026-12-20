-- Only multi-output transactions have a choice of ordering.
copy (
 with x as (
 select b.id,b.actor,b.seq,b.vout,
 '@C@|'||lower(e.bet_txid)||'|'||b.vout::varchar||'|' as prefix
 from 'original/reference/@C@.parquet' b join 'ledger/@C@-events.parquet' e using(id)
 where b.outputs>1
 )
 select id,row_number() over(partition by actor,seq order by sha256(prefix||'left'),vout) as lp,
 row_number() over(partition by actor,seq order by sha256(prefix||'right'),vout) as rp
 from x order by id
) to '@C@.ranks' (delimiter ' ',header false);
