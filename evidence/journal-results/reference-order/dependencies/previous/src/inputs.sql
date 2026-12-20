CREATE TEMP VIEW events AS FROM 'ledger/@C@-events.parquet';
CREATE TEMP TABLE identities AS
 SELECT actor,h,pos,min(bet_txid) AS txid,bool_or(multi) AS grouped,min(nin) AS inputs,
 count(*) AS games,count(net) AS monetary,count(y) AS known_y,sum(nin) AS repeated_inputs
 FROM events WHERE executed GROUP BY actor,h,pos;
SELECT checked(count(*)=count(DISTINCT txid) AND count(DISTINCT txid)=count(DISTINCT (h,pos))
 AND countif(actor IS NULL OR inputs IS NULL OR inputs<1 OR games<1 OR (NOT grouped AND games<>1))=0,
 'an accepted transaction must have exactly one funding identity') FROM identities;
COPY (SELECT '@C@' AS chain_id,if(grouping(grouped)=1,'all',if(grouped,'multiple','single')) AS population,
 count(DISTINCT actor) AS actors,count(*) AS transactions,sum(games) AS games,
 sum(inputs) AS inputs_once_per_transaction,sum(repeated_inputs) AS inputs_once_per_wager,
 sum(known_y) AS outcomes,sum(monetary) AS net_outcomes,
 sum(games) FILTER(inputs>1) AS funded_by_several_inputs
 FROM identities GROUP BY GROUPING SETS ((grouped),()) ORDER BY ALL)
 TO 'history/@C@-identity-inputs.csv' (HEADER);
SELECT checked(count(*)=(SELECT sum(games) FROM identities)
 AND countif(multi AND actor IS NULL)=0,'wager-to-identity membership') FROM events WHERE executed;
