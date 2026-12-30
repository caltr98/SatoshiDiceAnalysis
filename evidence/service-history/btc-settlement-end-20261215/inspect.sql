create view ids as from read_csv('ids.tsv', delim='\t',header=false, columns={'a':'BIGINT','address':'VARCHAR'});
create table tx as
with parts as (select string_split(h,',') x, string_split(i,';') ins,string_split(o,';') outs
from read_csv('targets.gz',compression='gzip',header=false,delim=':',columns={'h':'VARCHAR','i':'VARCHAR','o':'VARCHAR'},max_line_size=16777216))
select to_timestamp(x[1]::bigint) at time zone 'UTC' as dt,x[2]::int b,x[3]::bigint id,x[5]::bigint fee,
list_transform(ins,z->string_split(z,',')::bigint[]) vin,list_transform(outs,z->string_split(z,',')::bigint[]) vout from parts;
create table payments as
with outputs as (select id,dt,b,unnest(vout) o,generate_subscripts(vout,1)-1 idx from tx)
select id,dt,b,idx,address,o[1] a,o[2] stake,count(*) over(partition by id) n from outputs join ids on o[1]=a;
create table spends as
with inputs as (select id,dt,b,unnest(vin) i from tx)
select id sid, dt sdt,b sb,i[3] id, i[4] idx,i[1] sa,i[2] val,count(*) over(partition by id) nt from inputs join ids on i[1]=a;
create table evidence as
select p.*,s.sid,s.sdt,s.sb,s.nt, len(t.vin) ni,len(t.vout) no_out,
list_distinct(list_transform(r.vin,x->x[1])) funders, list_transform(t.vout,x->x[1]) recipients,
list_filter(t.vout,x->list_contains(funders,x[1])) returned, t.vout
from payments p left join spends s using(id,idx) join tx r on p.id=r.id left join tx t on s.sid=t.id;
