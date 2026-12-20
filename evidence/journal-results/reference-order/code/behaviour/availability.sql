-- Settlement timing only. A transaction spending the payment itself establishes
-- a dependency even if the two transactions were confirmed in the same block.
CREATE TEMP VIEW events AS FROM '../ledger/@C@-events.parquet';
CREATE TEMP VIEW responses AS FROM '@C@/responses.parquet';
CREATE TEMP VIEW sources AS FROM '../previous/order/@C@-funds.parquet';
CREATE TEMP TABLE connected AS
 SELECT r.id,r.y,r.raise,r.before_sats,r.next_multi,r.h,r.next_h,
        prev.spend_key,prev.payout_height,prev.p,next_step.pos AS next_position,
        prev.bet_txid,prev.bet_vout,prev.txkey
 FROM responses r JOIN events prev ON prev.id=r.id
 JOIN events next_step ON r.next_token=next_step.id
 WHERE r.raise IS NOT NULL;
SELECT checked(count(*)=(SELECT count(raise) FROM responses)
 AND count(*)=count(DISTINCT id),'unique next wager') FROM connected;

-- Locate the exact spent payment output among the inputs of the next bet.
CREATE TEMP TABLE matched_transaction AS
 SELECT c.id,c.bet_txid,c.bet_vout,c.txkey,f.vout
 FROM connected c JOIN sources f
 ON c.next_h=f.h AND c.next_position=f.pos AND c.spend_key=f.parent;
