SET threads=2;
SET memory_limit='4GB';
COPY (
 SELECT b.multi, b.money_status, count(*) AS changed,
 sum(b.executed::int-a.executed::int) AS added_bets,
 sum((b.y IS TRUE)::int-(a.y IS TRUE)::int) AS added_wins,
 sum((b.y IS FALSE)::int-(a.y IS FALSE)::int) AS added_losses,
 count(b.b)-count(a.b) AS added_stakes, count(b.net)-count(a.net) AS added_net,
 count(b.cash_net)-count(a.cash_net) AS added_cash,
 countif(coalesce(b.f>0 AND b.y,false))-countif(coalesce(a.f>0 AND a.y,false)) AS added_refund_wins,
 sum(coalesce(b.f,0)-coalesce(a.f,0)) AS added_refund_sats,
 sum(coalesce(b.net,0)-coalesce(a.net,0)) AS net_delta_sats
 FROM 'baseline/ledger/BCH.parquet' a JOIN 'ledger/BCH.parquet' b USING(bet_txid, bet_vout)
 WHERE (b.executed,b.y,b.b,b.net,b.cash_net,b.f) IS DISTINCT FROM (a.executed,a.y,a.b,a.net,a.cash_net,a.f)
 GROUP BY ALL ORDER BY ALL
) TO 'BCH-changes.csv' (HEADER);
