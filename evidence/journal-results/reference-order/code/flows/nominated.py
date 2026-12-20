"""Only read output data in row groups matched by the five nominated hashes."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

keys = pq.read_table("nominated_key.parquet")["tx"].combine_chunks()


def pull(file,i):
    group = file.read_row_group(i,columns=["hash","block_number","outputs"],use_threads=False)
    return group.filter(pc.is_in(group["hash"],value_set=keys))


def find(path):
    file = pq.ParquetFile(path)
    if not file.metadata.num_rows:
        return []
    hashes = file.read(columns=["hash"],use_threads=False)["hash"].combine_chunks()
    return extract(file,pc.indices_nonzero(pc.is_in(hashes,value_set=keys)).to_pylist())


def extract(file,rows):
    if not rows:
        return []
    counts = [file.metadata.row_group(i).num_rows for i in range(file.num_row_groups)]
    ends = pc.cumulative_sum(pa.array(counts)).to_numpy()
    return [pull(file,i) for i in sorted(set(ends.searchsorted(rows,side="right")))]


for name,folder in (("bigquery", "../../../../../incoming/bigquery"), ("later","../previous/order/sources")):
    with ThreadPoolExecutor(max_workers=2) as pool:
        parts = [table for group in pool.map(find,sorted(Path(folder).glob("*.parquet"))) for table in group]
    print(name,sum(len(table) for table in parts))
    if parts:
        pq.write_table(pa.concat_tables(parts),"nominated_"+name+".parquet",compression="zstd")
print("PASS")
