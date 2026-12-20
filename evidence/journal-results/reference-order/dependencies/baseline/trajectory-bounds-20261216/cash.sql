SELECT coalesce(cash,0)::BIGINT,coalesce(gain,0)::BIGINT,gaps::BIGINT,token::BIGINT,outputs::BIGINT
FROM '@C@/inputs.parquet' ORDER BY actor,game,seq;
