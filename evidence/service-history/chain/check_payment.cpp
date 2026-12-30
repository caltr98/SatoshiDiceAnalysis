#include "../../database.hpp"

constexpr char data[] = R"SQL(
SET threads=1;
SET memory_limit='4GiB';
SET temp_directory='history/chain/tmp';
CREATE VIEW paid AS
 SELECT hash AS txid,block_number AS height,block_timestamp AS utc,inputs[1].addresses[1] AS sender,
        o.unnest.index AS vout, o.unnest.addresses[1] AS recipient,o.unnest.value::BIGINT AS satoshis
 FROM 'history/chain/reimbursement.parquet',unnest(outputs) o;
CREATE VIEW games AS
 SELECT g.payload.id AS game_id,g.payload.depositTxHash AS bet_txid,g.payload.vout AS bet_vout,
        g.payload.payoutTxHash AS payout_txid,
        (g.payload.betAmount::DECIMAL(18,8)*100000000)::BIGINT AS played_sats,
        (g.payload.refunded::DECIMAL(18,8)*100000000)::BIGINT AS refund_sats,
        (g.payload.payout::DECIMAL(18,8)*100000000)::BIGINT AS payout_sats
 FROM read_json_auto(['announcements/cache/game-946144.json','announcements/cache/game-982652.json'],union_by_name=true) g;
CREATE VIEW deposits AS
 SELECT g.*,x.height AS bet_height,x.sender,x.satoshis AS sent_sats,x.satoshis-g.played_sats AS excess_sats
 FROM games g JOIN paid x ON x.txid=g.bet_txid AND x.vout=g.bet_vout;
)SQL";

constexpr char checks[] = R"SQL(
CREATE VIEW reimbursement AS
 SELECT g.*,x.height AS reimbursement_height,x.utc AS reimbursement_utc,x.txid AS reimbursement_txid,
        x.vout AS reimbursement_vout,x.recipient,x.satoshis AS reimbursement_sats,
        g.excess_sats-g.refund_sats-x.satoshis AS unaccounted_excess_sats
 FROM deposits g JOIN paid x ON g.sender=x.recipient
 WHERE g.game_id=946144 AND x.txid='ba81d3438891677c6c9ec9c235a780aa6cdfc51f155f4a83ef8d465dcaaaa777';
SELECT CASE WHEN count(*)=4 AND count(DISTINCT hash)=4
 THEN true ELSE error('Unexpected public transaction inventory') END FROM 'history/chain/reimbursement.parquet';
SELECT CASE WHEN count(*)=1 AND bool_and(reimbursement_height>bet_height AND payout_txid IS NULL
 AND payout_sats=0 AND refund_sats=0 AND sent_sats=3448799768 AND played_sats=750000000
 AND reimbursement_sats=2698000000 AND unaccounted_excess_sats=799768)
 THEN true ELSE error('Loss or subsequent transfer changed') END FROM reimbursement;
SELECT CASE WHEN count(*)=1 AND bool_and(g.sender=x.recipient AND g.payout_sats+g.refund_sats=x.satoshis
 AND g.excess_sats=g.refund_sats AND x.satoshis=2375000000)
 THEN true ELSE error('Winning return including excess does not reconcile') END
 FROM deposits g JOIN paid x ON x.txid=g.payout_txid AND x.recipient=g.sender WHERE g.game_id=982652;
COPY reimbursement TO 'history/chain/reimbursements.csv' (HEADER);
COPY (FROM paid ORDER BY height,txid,vout) TO 'history/chain/outputs.csv' (HEADER);
)SQL";

int main() try {
    Database db;
    db.run(data);
    db.run(checks);
    db.show("FROM reimbursement");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
