"""One output per deposit. No network access and no changes to the earlier ledger."""
from collections import defaultdict
from decimal import Decimal
from itertools import groupby, chain, islice
import json
import os
import hashlib
import pyarrow as pa
import pyarrow.parquet as pq
from collect import ROOT, RAW, CACHES, cap, database, inventory, payload_games
from bch_integration import tail_game_audit as audit

os.chdir(ROOT)
EXTRA = {'block_timestamp':pa.timestamp('us'), 'target_outputs':pa.int64(), 'regime':pa.string(),
         'api_status':pa.string(), 'api_games':pa.int64(), 'api_matches':pa.int64(), 'api_unexpected':pa.int64(),
         'source':pa.string(), 'source_count':pa.int64(), 'record_conflict':pa.bool_(),
         'api_captured_utc':pa.string(), 'record_id':pa.string()}
FIELDS = {k:v for k,v in audit.FIELDS.items() if k not in ('block_pos','player_script','plaintext_seed','random_seed','seed_commit_txid')}
SCHEMA = pa.schema({**FIELDS,**EXTRA})
MONEY = Decimal(100000000)
SIGNATURE = ('id','roll','bet','win','betAmount','refunded','payout','error','payoutTxHash','overmax','depositAddress','playerAddress')


def archive_game(o):
    return dict(id=o['game_id'],roll=o['roll'],bet=o['roll_threshold'],win=o['win'],
                betAmount=Decimal(o['bet_sats'])/MONEY,payout=Decimal(o['payout_sats'])/MONEY,
                refunded=Decimal(o['refund_sats'] or 0)/MONEY,overmax=o['over_max'],error=o['error'],
                payoutTxHash=o['payout_txid'],playerAddress=o['player_address'])


def historical(db,totals):
    result = defaultdict(list)
    for o in db.sql('SELECT * FROM archive').to_arrow_table().to_pylist():
        result[o['deposit_txid'],o['deposit_vout']].append(('archive',archive_game(o)))
    add_caches(result,totals)
    return result


def add_caches(result,totals):
    for path in {cap.sha(p):p for p in CACHES}.values():
        for record in json.loads(path.read_bytes(),parse_float=Decimal):
            if record.get('fetch_status')=='ok' and record['response'].get('status')==200:
                add_games(result,totals,record)


def add_games(result,totals,record):
    for g in payload_games(record['response']):
        if g.get('depositTxHash') in totals:
            result[g['depositTxHash'],g.get('vout')].append(('cache',g))


def api_status(obj):
    response = obj.get('response')
    if obj.get('fetch_status')!='ok': return 'request_failed'
    if not isinstance(response,dict) or response.get('status')!=200: return 'api_error'
    if response.get('payload')==[]: return 'empty'
    return 'returned' if payload_games(response) else 'invalid_response'


def capture(tx):
    path = RAW/(tx+'.json')
    raw = path.read_bytes()
    obj = json.loads(raw,parse_float=Decimal)
    validate_capture(tx,obj,raw)
    return obj,hashlib.sha256(raw).hexdigest()


def validate_capture(tx,obj,raw):
    assert obj['txid']==tx
    if obj.get('body_sha256'):
        body = raw.split(b',"response":',1)[1][:-2]
        assert hashlib.sha256(body).hexdigest()==obj['body_sha256']


def index_games(games,tx,expected):
    by_index = defaultdict(list)
    for g in games:
        if g.get('depositTxHash')==tx and type(g.get('vout')) is int and g['vout'] in expected:
            by_index[g['vout']].append(('api',g))
    return by_index


def response_metadata(obj,digest,games,by_index):
    return dict(api_status=api_status(obj),api_games=len(games),
                api_unexpected=len(games)-sum(map(len,by_index.values())),
                api_captured_utc=obj.get('captured_at_utc'),capture_sha256=digest,
                response_body_sha256=obj.get('body_sha256'))


def disagreements(records):
    for field in SIGNATURE:
        values = {g[field] for _,g in records if g.get(field) is not None}
        if len(values)>1:
            return True
    return False


def check_game(row,game,rule):
    audit.parse_game(row,game,rule)
    audit.validate(row)
    if type(game.get('id')) is not int:
        audit.finish(row,'review',['missing_or_invalid_game_id'])
    return row


def verify(row,game,rule):
    try:
        return check_game(row,game,rule)
    except (ValueError,TypeError,ArithmeticError,OverflowError,AttributeError) as exc:
        return audit.finish(row,'review',['invalid_operator_field',type(exc).__name__])


def checked(row,records):
    if not records:
        reason = 'missing_index' if row['api_status']=='returned' else row['api_status']
        return audit.finish(row,'no_operator_record',[reason])
    rule = dict(roll_threshold=row['rule_threshold'],multiplier_decimal=str(row.pop('multiplier_decimal')))
    return verify(row,records[0][1],rule)


def combine(d,meta,api,other):
    records = api+other
    d.update(meta,matched_operator=bool(records),rule_threshold=d.pop('roll_threshold'),api_matches=len(api))
    d.update(source='+'.join(dict.fromkeys(k for k,_ in records)),source_count=len(records),
             record_conflict=disagreements(records),record_id=d['bet_txid']+':'+str(d['bet_vout']))
    return checked(d,records)


def transaction(tx,rows,history):
    obj,digest = capture(tx)
    games = payload_games(obj['response']) if api_status(obj)=='returned' else []
    by_index = index_games(games,tx,{r['bet_vout'] for r in rows})
    meta = response_metadata(obj,digest,games,by_index)
    return [combine(d,meta,by_index.get(d['bet_vout'],[]),history.get((tx,d['bet_vout']),[])) for d in rows]


def stream(cursor):
    while batch:=cursor.fetchmany(8192):
        names = [col[0] for col in cursor.description]
        for values in batch:
            yield dict(zip(names,values))


def batches(rows,history):
    groups = groupby(rows,lambda r:r['bet_txid'])
    events = chain.from_iterable(transaction(tx,list(group),history) for tx,group in groups)
    while buf:=list(islice(events,8192)):
        yield pa.Table.from_pylist(buf,schema=SCHEMA)


def write_stage(writer,records):
    completed = 0
    for batch in records:
        writer.write_table(batch)
        completed += len(batch)
        print(cap.utc(),completed,'outputs checked',flush=True)


def stage(db,history):
    rows = stream(db.execute('SELECT * FROM inputs ORDER BY bet_txid, bet_vout'))
    with pq.ParquetWriter('observations.tmp',SCHEMA) as writer:
        write_stage(writer,batches(rows,history))
    os.replace('observations.tmp','observations.parquet')


def prepare(db):
    totals = inventory(db)
    assert {p.stem for p in RAW.glob('*.json')}==set(totals)
    db.execute((ROOT/'inputs.sql').read_text())
    assert db.sql('SELECT count(*),count(roll_threshold),count(block_timestamp) FROM inputs').fetchone()==(2756803,)*3
    return historical(db,totals)


if __name__=='__main__':
    db = database()
    stage(db,prepare(db))
    db.execute((ROOT/'report.sql').read_text())
    print(cap.utc(),'audit complete')
