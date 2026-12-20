attach '../../../../work/bch-payout-placebo-20261207/search.duckdb' as paid_cache (read_only);
create temp table heur as select s.event_id,s.bet_txid,s.payout_txid,s.payout_block,s.out_index,s.payout_sats,p.payer,p.address,p.value_sats,w.sender,l.game_id,l.recorded,l.payout_txid_claim,l.block_height,l.settlement_txid
from sp s join paid_cache.paid p using(payout_txid,out_index) join paid_cache.wanted w using(event_id,bet_txid) join l using (bet_txid,bet_vout);
create temp table treasury as select distinct payer from heur where recorded and payout_txid=payout_txid_claim;
create temp table candidates as select p.*,q.payout_txid is not null or r.spend_hash is not null is_used, h.bet_txid as old_tx,h.game_id as old_game
from paid_cache.paid p join treasury using(payer)
left join (select distinct payout_txid from lc) q using(payout_txid)
left join (select distinct spend_hash from po) r on r.spend_hash=p.payout_txid
left join heur h on h.payout_txid=p.payout_txid and h.out_index=p.out_index;
create temp table tx as select x.*, m.bet_txid,m.bet_vout,m.block_height,m.disposition,m.recorded,m.game_id,m.operator_win,m.ledger_win, m.target_outputs,
m.payout_txid_claim, m.direct_sats
from candidates x join (select l.*,i.raw_node,(l.sent_sats::hugeint*(multiplier*100)::bigint//100)::bigint required
from l join bet_input i using(bet_txid, bet_vout)) m on x.address=m.raw_node and x.value_sats=m.required and x.block_number>=m.block_height;
copy tx to 'cash/house-matches.parquet';
copy candidates to 'cash/house-outs.parquet';
copy heur to 'cash/legacy.parquet';
select count(*) as candidates, count(distinct (payout_txid,out_index)) payments from tx;
