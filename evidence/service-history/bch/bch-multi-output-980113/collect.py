"""Acquire one complete response per BCH funding transaction."""
import concurrent.futures
import hashlib
import http.client
import json
from pathlib import Path
import sys
import threading
import time
import urllib.request
import duckdb

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1] / 'SatoshiDiceAnalysis'
sys.path.insert(0, str(PROJECT))
from bch_integration import tail_game_capture as cap
from scripts.materialize_bch_fairness_wagers import payload_games

SNAP = ROOT.parent / 'bch-refresh-980113'
RAW = ROOT / 'raw'
TAIL = SNAP / 'rules/game-api/responses'
CACHES = cap.CACHES + [SNAP / 'ledger/finalize/fairness/raw/ambiguous_api_responses.json']
stop = threading.Event()
gate = threading.Lock()
next_start = 0.0


def database():
    db = duckdb.connect(config={'threads':4, 'memory_limit':'8GB'})
    db.execute(f"""CREATE VIEW deposits AS SELECT * FROM '{SNAP.as_posix()}/ledger/finalize/outpoint-reconciliation.parquet'
                   WHERE disposition='multiple_target_outputs'""")
    return db


def inventory(db):
    rows = db.sql("""select bet_txid, count(*) n, min(block_height) h, max(target_outputs) expected
                     from deposits group by 1 order by h, bet_txid""").fetchall()
    assert len(rows)==55120 and sum(r[1] for r in rows)==2756803
    assert all(n==expected and 478559<=h<=980113 for _,n,h,expected in rows)
    return {tx:n for tx,n,_,_ in rows}


def read_record(path):
    raw = path.read_bytes()
    obj = json.loads(raw)
    if obj.get('body_sha256'):
        assert hashlib.sha256(raw.split(b',"response":',1)[1][:-2]).hexdigest()==obj['body_sha256']
    return obj


def complete(record, tx, count):
    response = record.get('response') or {}
    if record.get('fetch_status')!='ok' or response.get('status')!=200:
        return False
    games = payload_games(response)
    return len({g.get('vout') for g in games if g.get('depositTxHash')==tx})==count


def cached(totals):
    result = {}
    for path in CACHES:
        for record in json.loads(path.read_bytes()):
            try_cache(result, record, totals, path)
    return result


def try_cache(result, record, totals, path):
    query = urllib.parse.urlsplit(record['url']).query
    for tx in urllib.parse.parse_qs(query).get('txid', []):
        if tx in totals and complete(record,tx,totals[tx]):
            result[tx] = dict(record,txid=tx,cached_source=str(path))


def reuse_tail(tx, n):
    path = TAIL / (tx+'.json')
    obj = read_record(path)
    if obj['txid']==tx and complete(obj,tx,n):
        cap.atomic_bytes(RAW / path.name, path.read_bytes())


def reuse(totals):
    history = cached(totals)
    tail = {p.stem for p in TAIL.glob('*.json')}
    for tx in totals.keys() & tail:
        reuse_tail(tx, totals[tx])
    return history


def wait_turn():
    global next_start
    with gate:
        time.sleep(max(0, next_start-time.monotonic()))
        cap.wait_limit()
        next_start = time.monotonic()+0.5


def request(tx, url, dest):
    req = urllib.request.Request(url,headers={'User-Agent':cap.UA})
    with urllib.request.urlopen(req,timeout=30) as resp:
        body = cap.valid_body(resp.read())
    cap.store_response(dest,tx,url,body)


def failure(tx,url,exc,attempt):
    code = getattr(exc,'code',None)
    if getattr(exc,'headers',None):
        cap.rate_limit(exc.headers.get('Retry-After'),attempt)
    if attempt==3:
        record_error(tx,url,exc,code)


def record_error(tx,url,exc,code):
    cap.write(RAW / (tx+'.json'),cap.error_record(tx,url,exc))
    print(cap.utc(),tx,str(exc),flush=True)
    if code in (401,403,407,429,451) or isinstance(exc,cap.InvalidGameBody) or 'CERTIFICATE_VERIFY_FAILED' in str(exc):
        stop.set()


def download(tx,dest):
    url = cap.API+'?txid='+tx
    for attempt in range(1,4):
        wait_turn()
        if stop.is_set() or fetch(tx,url,dest,attempt):
            return


def fetch(tx,url,dest,attempt):
    try:
        request(tx,url,dest)
        return True
    except (OSError,http.client.HTTPException,cap.InvalidGameBody) as exc:
        failure(tx,url,exc,attempt)


def acquire(tx,history):
    dest = RAW / (tx+'.json')
    if tx in history:
        cap.write(dest,history[tx])
    else:
        download(tx,dest)


def worker(queue,history):
    while not stop.is_set():
        tx = next(queue,None)
        if tx is None:
            return
        acquire(tx,history)


def run(queue,history):
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [pool.submit(worker,queue,history) for _ in range(2)]
        for future in concurrent.futures.as_completed(tasks):
            future.result()


def collect(totals):
    history = reuse(totals)
    remaining = [tx for tx in totals if not (RAW / (tx+'.json')).exists()]
    print(cap.utc(),len(remaining),'pending including',len(history),'historical cache entries')
    run(iter(remaining),history)
    print(cap.utc(),'paused for access review' if stop.is_set() else 'finished')


if __name__=='__main__':
    RAW.mkdir(exist_ok=True)
    with cap.worker_lease(ROOT,'collect'):
        collect(inventory(database()))
    sys.exit(int(stop.is_set()))
