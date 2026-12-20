CREATE OR REPLACE TEMP VIEW prices AS
 SELECT date::DATE AS dt,(close_usd::DECIMAL(26,12)*1000000000000::DECIMAL(13,0))::BIGINT AS px
 FROM 'evidence/prices/daily-chain-usd.parquet' WHERE chain_id='BCH';
CREATE OR REPLACE TEMP VIEW prior AS SELECT bet_txid, bet_vout, id old_id,old_i,
 price AS old_price,y::BOOLEAN AS old_y,net AS old_net,b AS old_b,actor AS old_actor,m AS old_m,
 event_id AS old_event FROM 'R0/output/BCH-events.parquet';
CREATE OR REPLACE TEMP VIEW candidate AS FROM 'ledger/BCH.parquet';
CREATE TEMP TABLE payments AS SELECT bet_txid,bet_vout,payout_txid AS spend_key,r_day,NULL::BIGINT AS mining_fee,
 if(settlement_txid IS DISTINCT FROM payout_txid,settlement_txid,NULL) AS other_key
 FROM 'ledger/BCH.parquet';
CREATE OR REPLACE TEMP VIEW enriched AS
 SELECT 'BCH' AS chain_id, row_number() OVER (ORDER BY o.h,o.pos,o.bet_vout)::INT AS id,
 coalesce(z.old_event,'BCH:'||o.bet_txid||':'||o.bet_vout) AS event_id,
 o.bet_txid,o.bet_vout,o.h,o.pos,o.physical,o.reconstructed,o.block_size,o.tx_min,o.tx_max,
 o.actor,o.txkey,o.nin,o.nout,o.utc_time::DATE AS day,o.utc_time,
 c.game::VARCHAR game,dense_rank() OVER(ORDER BY c.game)::INT AS g,c.era::VARCHAR era,
 c.multi::BOOLEAN AS multi,c.barrier::BOOLEAN AS barrier,c.executed::BOOLEAN AS executed,
 c.y::INT AS y,c.y::INT AS payment_y,
 c.d::BIGINT AS d,c.b::BIGINT AS b,c.p::BIGINT AS p,c.f::BIGINT AS f,
 c.r::BIGINT AS r,c.a::BIGINT AS a,c.net::BIGINT AS net,c.cash_net::BIGINT AS cash_net,
 c.alt_net::BIGINT AS alt_net,c.m_num::BIGINT AS m_num,c.m_den::BIGINT AS m_den,c.prob,c.prob_lo,c.prob_hi,
 c.fee,c.loss_floor,c.loss_rate,c.sched_win::BIGINT AS sched_win,c.sched_loss::BIGINT AS sched_loss,
 c.payout_txid,c.payout_height,c.reimbursement_height,
 pay.spend_key, pay.r_day, pay.mining_fee, pay.other_key,
 c.status,c.money_status,
 z.old_id,z.old_i,z.old_price,z.old_y,z.old_net,z.old_b,z.old_actor,z.old_m
 FROM 'order/BCH.parquet' o JOIN candidate c USING(bet_txid,bet_vout,h)
 LEFT JOIN prior z USING(bet_txid,bet_vout) LEFT JOIN payments pay USING(bet_txid,bet_vout);
COPY (
 SELECT e.*,v.px AS price,if(r>0,w.px,v.px) AS refund_price,
 ((cash_net-coalesce(r,0))::HUGEINT*v.px+coalesce(r,0)::HUGEINT*refund_price)::DECIMAL(38,0) AS cash_value,
 (b::HUGEINT*m_num//m_den)::BIGINT AS q, round(prob*131072)::INT AS pi,
 round(prob_lo*131072)::INT AS pi_low,round(prob_hi*131072)::INT AS pi_high,
 coalesce(executed AND barrier AND NOT multi AND b>0 AND m_num>0 AND m_den>0 AND actor IS NOT NULL,false) AS eligible
 FROM enriched e LEFT JOIN prices v ON e.day=v.dt LEFT JOIN prices w ON e.r_day=w.dt
 ORDER BY id
) TO 'ledger/BCH-events.parquet' (COMPRESSION ZSTD);
CREATE VIEW ev AS FROM 'ledger/BCH-events.parquet';
COPY (SELECT status,executed,barrier,multi,count(*) AS n,count(y) AS known_y,count(b) AS played,
 count(net) AS known_net,count(cash_net) AS known_cash,countif(eligible) AS sequential,
 countif(executed AND actor IS NULL) AS missing_actor,countif(executed AND price IS NULL) AS missing_price,
 countif(r>0 AND refund_price IS NULL) missing_r,countif(old_price<>price) price_diff,
 countif(old_actor<>actor) actor_diff,countif(d<>old_b) amount_diff,
 countif(executed AND m_num IS NULL) missing_rates
 FROM ev GROUP BY ALL ORDER BY ALL) TO 'qa/events-BCH.csv' (HEADER);
SELECT checked(count(*)=(SELECT count(*) FROM 'order/BCH.parquet')
 AND count(*)=count(DISTINCT (bet_txid,bet_vout)) AND count(*)=count(DISTINCT id)
 AND count(*)=count(DISTINCT event_id) AND countif(old_actor<>actor OR old_price<>price OR old_b<>d)=0
 AND countif(executed AND (NOT barrier OR price IS NULL OR price<=0 OR (r>0 AND refund_price IS NULL)))=0,
 'Eligibility, price, previous identity, or outpoint mismatch BCH') FROM ev;
SELECT checked(countif(executed AND (net<>p-b OR cash_net<>p+f+r+a-d OR b<=0 OR b>d
 OR (pi IS NOT NULL AND (pi<pi_low OR pi>pi_high OR pi_low<=0 OR pi_high>=131072)) OR
 (m_num IS NOT NULL AND m_den<=0)))=0 AND countif(eligible AND multi)=0,
 'Accounting or historical terms BCH') FROM ev;
