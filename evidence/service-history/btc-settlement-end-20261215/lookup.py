from pathlib import Path
import sys

def midpoint(f, lo, hi):
    f.seek((lo+hi)//2)
    if f.tell()>lo: f.readline()
    pos = f.tell()
    line = f.readline()
    return pos, line.strip().split(b',')

def seek(f, key, lo, hi):
    if hi < lo: raise ValueError(key)
    pos, fields = midpoint(f,lo,hi)
    if len(fields)!=2 or int(fields[-1])>key: return seek(f,key,lo,(lo+hi)//2-1)
    if int(fields[-1])==key: return fields[0].decode()
    return seek(f,key,f.tell(),hi)

path = Path('chain-inputs/mapTxHash2Ids.csv')
with path.open('rb') as f:
    for key in map(int,sys.argv[1:]):
        print(key, seek(f,key,0,path.stat().st_size))
