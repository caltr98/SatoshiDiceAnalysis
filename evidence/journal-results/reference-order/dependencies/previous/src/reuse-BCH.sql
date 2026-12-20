-- Match the specific output, not every payment in the same transaction.
CREATE TEMP VIEW winners AS FROM 'ledger/BCH-first-wins.parquet';
CREATE TEMP TABLE funded AS SELECT w.*,v.payment_vout FROM winners w JOIN 'ledger/BCH-events.parquet' e ON w.id=e.id AND w.bet_vout=e.bet_vout AND w.txkey=e.txkey
 JOIN (SELECT bet_txid,bet_vout,payment_vout FROM 'ledger/BCH.parquet') v ON v.bet_txid=e.bet_txid AND v.bet_vout=e.bet_vout;
SELECT checked(count(*)=(SELECT count(*) FROM winners) AND count(DISTINCT id)=count(*)
 AND count(DISTINCT (spend_key,payment_vout)) FILTER(payment_vout IS NOT NULL)=count(payment_vout),
 'missing or duplicated first payment') FROM funded;
CREATE TEMP VIEW deps AS FROM 'order/BCH-funds.parquet';
CREATE TEMP TABLE users AS
 SELECT DISTINCT s.h,s.pos,s.actor,f.parent,f.vout,s.multi
 FROM deps f JOIN (SELECT DISTINCT h,pos,actor,multi FROM 'ledger/BCH-events.parquet' WHERE executed) s USING(h,pos);
CREATE TEMP TABLE reuse AS
 WITH linked AS (
 SELECT w.id, bool_or(b.actor=w.actor) AS by_same, bool_or(b.actor<>w.actor) AS by_other,
 bool_or(b.actor=w.actor AND NOT b.multi) AS by_individual, bool_or(b.actor=w.actor AND b.multi) AS by_multiple
 FROM funded w JOIN users b ON w.spend_key=b.parent AND w.payment_vout=b.vout
 GROUP BY 1)
 SELECT w.*,by_same,by_other,by_individual,by_multiple FROM funded w LEFT JOIN linked USING(id);
COPY (SELECT 'BCH' AS chain_id,cohort,count(*) AS wager_winners,count(payment_vout) AS traced,
 countif(by_same) AS same_identity,countif(by_other) AS distinct_identity,
 countif(by_individual) AS reused_single,countif(by_multiple) AS reused_multi
 FROM reuse GROUP BY ALL ORDER BY ALL) TO 'history/BCH-first-reuse.csv' (HEADER);
