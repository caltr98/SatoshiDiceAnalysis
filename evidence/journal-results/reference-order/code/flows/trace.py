"""Retrieve only first spends and missing betting transactions. No payout decisions here."""
import bisect
import itertools
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import strftime

import duckdb
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

db = duckdb.connect(config={"threads":2, "memory_limit":"4GB", "preserve_insertion_order":False})
db.execute("SET temp_directory='spill'")
db.execute("CREATE TABLE need AS FROM 'candidates.parquet' ANTI JOIN '../previous/figure4/alternatives/BCH_in.parquet' USING(parent,vout)")
parents = db.sql("select distinct parent from need").to_arrow_table()["parent"].combine_chunks()
wagers = db.sql("""
    select distinct bet_txid from '../payments/candidates.parquet'
    anti join '../previous/figure4/BCH_users.parquet' on bet_txid=tx where prior_claim is null
""").to_arrow_table()["bet_txid"].combine_chunks()
print("payouts to trace",len(parents),"new possible wagers",len(wagers))

head = "inputs.list.element."
tail = "outputs.list.element."
primary = head + "spent_transaction_hash"
columns = ["hash", "block_number", "input_count", primary, head + "index", head + "spent_output_index",
           head + "value", tail + "index", tail + "value", tail + "addresses", tail + "script_hex"]


def selected_rows(file):
    table = file.read(columns=["hash", primary], use_threads=False)
    inputs = table["inputs"].combine_chunks()
    keys = pc.struct_field(inputs.values, "spent_transaction_hash")
    hits = pc.indices_nonzero(pc.is_in(keys, value_set=parents))
    return set(pc.indices_nonzero(pc.is_in(table["hash"], value_set=wagers)).to_pylist()) | {bisect.bisect_right(inputs.offsets.to_numpy(),h)-1 for h in hits.to_pylist()}


def groups(file, rows):
    counts = (file.metadata.row_group(i).num_rows for i in range(file.num_row_groups))
    ends = list(itertools.accumulate(counts))
    for group, hits in itertools.groupby(sorted(rows), lambda row: bisect.bisect_right(ends,row)):
        start = ends[group-1] if group else 0
        yield group, [r-start for r in hits]


def matches(path):
    file = pq.ParquetFile(path)
    rows = selected_rows(file) if file.metadata.num_rows else set()
    pieces = [file.read_row_group(i,columns=columns,use_threads=False).take(ids) for i,ids in groups(file,rows)]
    return pa.concat_tables(pieces) if pieces else None


def collect(files, name):
    with ThreadPoolExecutor(max_workers=2) as pool:
        selected = [part for part in pool.map(matches,files) if part is not None]
    print(strftime('%T'), name, len(files), len(selected), sum(len(x) for x in selected))
    if selected:
        pq.write_table(pa.concat_tables(selected),name,compression='zstd')


def source_files(folder):
    return sorted(Path(folder).glob("*.parquet"))


for name,folder in (("bigquery", "../../../../../incoming/bigquery"), ("later","../previous/order/sources")):
    files = source_files(folder)
    assert files
    print(strftime('%T'), name, len(files))
    collect(files, "matches_"+name+".parquet")
print(strftime('%T'), "PASS")
