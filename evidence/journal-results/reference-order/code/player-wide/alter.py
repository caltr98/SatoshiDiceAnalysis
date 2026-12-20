"""Reorder whole betting transactions within player and block, retaining barriers."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import duckdb


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("chain", choices=["BTC", "BCH"])
parser.add_argument("scenario", choices=["latest", "shuffled"])
args = parser.parse_args()
chain = args.chain
db = duckdb.connect(config={
    "threads": 2, "memory_limit": "4GB", "preserve_insertion_order": False,
    "temp_directory": "spill/tmp",
})
db.execute(f"""
create macro checked(ok, msg) as case when coalesce(ok,false) then true else error(msg) end;
create view original as from '../candidate/strategy/{chain}-player.parquet';
create view paths as from '../candidate/previous/order/{chain}-pairs.parquet';
create view events as from '../ledger/{chain}-events.parquet';
""")

# Reuse the reference Kahn sorter by replacing physical positions with priority
# ranks, numbered from one (first choice) within each player's block.
if args.scenario == "latest":
    db.execute("create view priorities as select actor,h,pos,-pos::bigint priority from original")
else:
    db.execute("""
    create view priorities as
    select t.actor,t.h,t.pos,
      case when regexp_full_match(e.bet_txid,'[0-9A-Fa-f]{64}')
           then sha256(lower(e.bet_txid)) else error('Invalid transaction identifier') end priority
    from original t join events e on t.token=e.id;
    """)

db.execute("""
create temp table nodes as
select actor,h,pos,(row_number() over(partition by actor,h order by priority,pos))::int pref
from priorities;
select checked(count(*)=(select count(*) from original) and count(distinct(h,pos))=count(*)
 and countif(actor is null or h is null or pos is null)=0, 'Transaction coverage') from nodes;
create temp table edges as
select a.actor,a.h,a.pref src,b.pref dst
from paths p join nodes a on p.h=a.h and p.src=a.pos
join nodes b on p.h=b.h and p.dst=b.pos and a.actor=b.actor;
create temp table affected as select distinct actor,h from edges where src>dst;
""")

# If priority order already respects every path, it is the greedy order.
# Otherwise the sorter needs the entire block, including its independent bets.
with TemporaryDirectory(dir=".") as scratch:
    edges = Path(scratch, "edges.txt")
    ranks = Path(scratch, "ranks.txt")
    db.execute(f"""
    copy (select n.actor,n.h,n.pref,coalesce(e.dst,-1)
      from nodes n join affected using(actor,h)
      left join edges e on n.actor=e.actor and n.h=e.h and n.pref=e.src
      order by 1,2,3,4) to '{edges.as_posix()}' (header false, delimiter ' ');
    """)
    with edges.open("rb") as src, ranks.open("wb") as dst:
        subprocess.run(["../strategy/kahn"], stdin=src, stdout=dst, check=True)
    db.execute(f"""
    create temp table ranks as from read_csv('{ranks.as_posix()}',delim=' ',header=false,auto_detect=false,
      columns={{'actor':'int','h':'int','pref':'int','slot':'int'}});
    """)

db.execute("""
create temp table ordered as
select n.*,coalesce(r.slot,n.pref) slot
from nodes n left join ranks r using(actor,h,pref);
select checked(count(*)=(select count(*) from nodes) and count(distinct(actor,h,slot))=count(*)
 and countif(slot<=0)=0,'Order is not a permutation') from ordered;
select checked(count(*)=(select count(*) from ranks) and count(slot)=count(*),'Partial reorder')
from nodes join affected using(actor,h) left join ranks using(actor,h,pref);
select checked(count(*)=(select count(*) from edges) and count(*) filter(a.slot>=b.slot)=0,
 'Violated spending dependency')
from edges e join ordered a on a.actor=e.actor and a.h=e.h and a.pref=e.src
join ordered b on b.actor=e.actor and b.h=e.h and b.pref=e.dst;

-- Once a transaction is eligible every intervening choice must outrank it.
-- A rolling maximum avoids enumerating all pairs in large player histories.
create temp table eligible as
select r.actor,r.h,r.pref,r.slot,coalesce(max(p.slot),0) last_dep
from ranks r left join edges e on e.actor=r.actor and e.h=r.h and e.dst=r.pref
left join ranks p on p.actor=e.actor and p.h=e.h and p.pref=e.src group by all;
select checked(count(*) filter(worst>pref)=0,'Missed an eligible transaction') from (
 select pref,max(pref) over(partition by actor,h order by slot
   rows between (slot-last_dep-1) preceding and 1 preceding) worst
 from eligible
);
create temp table sequence as
select actor,h,pos,(row_number() over(partition by actor order by h,slot))::int new_rank
from ordered;
""")
db.execute(f"""
create temp view revised as
select t.* replace(s.new_rank as arank,s.new_rank as seq)
from original t join sequence s using(actor,h,pos);
select checked(count(*)=(select count(*) from original) and count(distinct(actor,seq))=count(*)
 and countif(arank<>seq)=0,'Invalid player history') from revised;
copy revised to '{chain}-input.parquet' (compression zstd);
copy (select '{args.scenario}' scenario,count(*) transactions,countif(t.arank<>s.new_rank) changed,
 (select count(*) from edges) paths_verified,(select count(*) from affected) blocks_sorted
 from original t join sequence s using(actor,h,pos))
 to '{chain}-order-audit.csv' (header);
""")
db.close()
