select token::bigint,coalesce(b,0)::bigint,coalesce(n,0)::bigint,coalesce(d,0)::bigint,
 coalesce(y,-1)::bigint, (reason='eligible')::bigint,actor::bigint,game::bigint
 from '@INPUT@.parquet' order by actor,game,seq;
