-- Reconstruct the accepted index and the game-ID alternative at the bet level.
CREATE VIEW ev AS FROM '../ledger/BCH-events.parquet';
CREATE VIEW wagers AS FROM '../ledger/BCH.parquet';
CREATE VIEW responses AS FROM 'BCH/responses.parquet';
CREATE TEMP TABLE candidates AS
SELECT h,pos,e.actor,id,bet_vout,game_id,e.b,e.executed,w.recorded
FROM (SELECT h,pos,actor,id,bet_vout,bet_txid,b,executed FROM ev WHERE barrier AND multi) e
JOIN (SELECT bet_txid,bet_vout,game_id,recorded FROM wagers WHERE multi) w
USING(bet_txid,bet_vout);
SELECT checked(count(*)=(SELECT count(*) FROM ev WHERE barrier AND multi)
 AND count(*)=count(DISTINCT id),'multi-output join') FROM candidates;
CREATE TEMP TABLE ranked AS
SELECT h,pos,min(id) AS token,count(*) AS n,bool_and(executed AND b IS NOT NULL) AS complete,
 bool_and(executed AND recorded AND game_id IS NOT NULL AND b IS NOT NULL)
   AND count(DISTINCT game_id)=count(*) AS comparable,
 arg_min(bet_vout,game_id) AS first_id, min(bet_vout) AS first_index,
 arg_min(b,game_id) AS id_stake, first(b ORDER BY bet_vout) AS index_stake,
 min(b)<>max(b) AS varied
FROM candidates GROUP BY h,pos;
COPY (SELECT complete,comparable,coalesce(varied,false) AS varied,count(*) AS transactions,
 countif(comparable AND first_id<>first_index) AS changed_output,
 countif(comparable AND id_stake<>index_stake) AS changed_stake
FROM ranked GROUP BY ALL ORDER BY ALL) TO 'BCH/id-all.csv' (HEADER);
SELECT checked(count(*)=count(token) AND
 countif(r.complete IS DISTINCT FROM t.complete OR
          (t.complete AND r.next_b IS DISTINCT FROM t.index_stake))=0,
 'first index in linked pairs') FROM responses r LEFT JOIN ranked t ON r.next_token=t.token
WHERE r.next_multi;
COPY (SELECT y,count(*) AS candidates,count(next_b) AS next_stake,
 countif(comparable) AS comparable,countif(comparable AND varied) AS mixed,
 countif(comparable AND low_b<=b AND b<high_b) AS split_increase,
 countif(comparable AND first_id<>first_index) AS changed_output,
 countif(comparable AND id_stake<>index_stake) AS changed_stake,
 countif(comparable AND (id_stake>b)<>(index_stake>b)) AS changed_response
FROM responses r JOIN ranked t ON r.next_token=t.token
GROUP BY y ORDER BY y) TO 'BCH/id-pairs.csv' (HEADER);
