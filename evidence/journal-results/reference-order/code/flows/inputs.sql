create view bets as from '@ledger/@chain-events.parquet' where executed;
select checked(count(*) = count(distinct(txkey,bet_vout)) and count(txkey) = count(*)
 and count(bet_vout) = count(*) and min(b)>0 and min(p)>=0, 'wager keys or values'),
 count(*), count(b), sum(b), countif(p>0), sum(p), min(h), max(h) from bets;
create temp table us as select txkey tx, min(actor) actor, sum(b)::bigint stake,
 count(*) bets, min(nin) nin, count(b) known, sum(b) filter (net is not null) turnover,
 count(net) priced, count(p) paid_count
 from bets group by txkey;
create view ins as from '../previous/figure4/@chain_inputs.parquet' semi join us using(tx);
create view src as from '../previous/figure4/@chain_sources.parquet';
create view meta as from '../previous/figure4/meta.parquet';
create view original as from '../previous/figure4/@chain_paid.parquet';
create view spent as from '../previous/figure4/@chain_spend.parquet';
create view allnodes as from '../previous/figure4/alternatives/@chain_nodes.parquet';
create view vin as from '../previous/figure4/alternatives/@chain_in.parquet';
create view vout as from '../previous/figure4/alternatives/@chain_out.parquet';
