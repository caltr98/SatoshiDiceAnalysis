SELECT coalesce(b,0)::BIGINT,coalesce(n,0)::BIGINT,coalesce(d,0)::BIGINT,arank::BIGINT,h::BIGINT,
 game::BIGINT,token::BIGINT,flags::BIGINT,0::BIGINT,
 coalesce(y,-1)::BIGINT,(reason='eligible')::BIGINT,fixed::BIGINT,actor::BIGINT
 FROM '@C@/inputs.parquet' ORDER BY actor,game,seq;
