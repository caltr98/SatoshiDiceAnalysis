CREATE MACRO check_rule(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END;
CREATE MACRO partition_name(even_hash) AS if(even_hash,'discovery','check');
CREATE MACRO clean_id(s) AS replace(replace(lower(s),' ','-'),'/','-');
SELECT check_rule(version()='v1.5.5','DuckDB version');

-- All fields remain text so that BTC displays such as 64000.000 retain their precision.
CREATE TABLE cash AS FROM read_csv('history/register/bch-rules.csv',all_varchar=true);
CREATE TABLE rules AS FROM cash LIMIT 0;
CREATE TABLE targets AS
 SELECT address,threshold::BIGINT AS threshold,advertised,archived_edge_percent,
        menu_min_sats::BIGINT AS minimum_stake,menu_max_sats::BIGINT AS maximum_stake,
        precise_schedule::DOUBLE AS january_model
 FROM read_csv('multipliers.csv',all_varchar=true);
SELECT check_rule(count(*)=27 AND count(DISTINCT threshold)=27 AND count(DISTINCT address)=27
 AND min(threshold)=1 AND max(threshold)=64000,'BTC catalogue') FROM targets;

-- Keep the rational form alongside its decimal display. Binary64 operation order is tested separately.
CREATE TABLE hypotheses AS
 WITH rational AS (
   SELECT address,threshold,r.*,
      CASE WHEN threshold=1 THEN 64000 WHEN coeff=0 THEN 65000
           ELSE coeff*65536+offset_n*threshold END AS numerator,
      CASE WHEN threshold=1 THEN 1 WHEN coeff=0 THEN threshold ELSE 1000*threshold END AS denominator
   FROM targets CROSS JOIN rates r
 )
 SELECT *,numerator/denominator AS gross,concat(numerator,'/',denominator) AS exact_rate,
        concat(loss_n,'/',loss_d) AS fraction FROM rational;
SELECT check_rule(count(*)=27 AND bool_and(gross=january_model),'January menu model')
 FROM hypotheses JOIN targets USING(address,threshold) WHERE code='BTC-6';

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'payout_candidate' AS component,
        concat(lower(code),'-candidate-',threshold) AS rule_id,
        'unresolved' AS evidence_status,'formula_only' AS time_basis,threshold,
        gross AS effective_multiplier,fraction AS loss_return_rate,
        minimum_return AS minimum_return_sats,fee AS payout_deduction_sats,
        if(code='BTC-3a','../payouts/additional.cpp','../payouts/formula.hpp') AS source,
        concat(code,'. Gross multiplier ',exact_rate,'. ',
          CASE WHEN threshold=1 THEN 'Fixed 64000x prize in all candidates. '
               WHEN threshold=64000 AND code='BTC-5' THEN 'The operator reported temporary removal. '
               ELSE '' END,
          CASE WHEN code='BTC-3' THEN 'Original comparison retained separately.'
               WHEN code='BTC-3a' THEN 'Additional May hypothesis.'
               ELSE 'Candidate only. Availability and timing require separate evidence.' END) AS note
 FROM hypotheses;

CREATE TABLE snapshots AS FROM 'history/limits/snapshots.csv';
SELECT check_rule(count(*)=37 AND countif(source_type='archived_menu')=27
 AND countif(max_sats<0)=2 AND countif(address IS NULL)=0
 AND countif(source_type='archived_menu' AND (minimum_stake<>min_sats OR maximum_stake<>max_sats))=0,
 'Menu identity, limits and negative displays')
 FROM snapshots LEFT JOIN targets ON dice_address=address AND snapshots.threshold=targets.threshold;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'menu_snapshot' AS component,
        concat('btc-menu-',strftime(observed_at,'%Y%m%d%H%M%S'),'-',threshold) AS rule_id,
        CASE WHEN max_sats<0 THEN 'unresolved' WHEN source_type='archived_menu' THEN 'documented'
             ELSE 'observed' END AS evidence_status,
        if(source_type='archived_menu','snapshot','forum_display') AS time_basis,
        CASE WHEN source_type='archived_menu' THEN observed_at END AS valid_from_utc,
        CASE WHEN source_type='archived_menu' THEN observed_at END AS valid_to_utc,
        threshold,CASE WHEN source_type='archived_menu' THEN advertised END AS advertised_multiplier,
        min_sats AS minimum_stake_sats,max_sats AS maximum_stake_sats,url AS source,
        concat(if(source_type='archived_menu',concat('Displayed edge ',archived_edge_percent,'%. '),
               concat('Forum display ',observed_at,'. ')),s.note) AS note
 FROM snapshots s JOIN targets USING(threshold);

-- A direct return requires a unique spend and a recipient match. Deposits may continue after the last such return.
CREATE TABLE deposits AS FROM 'history/chain/all-address-coverage.csv';
SELECT check_rule(count(*)=54 AND sum(deposits)=6421710 AND sum(swept)=1044
 AND sum(after_wager)=0 AND sum(after_spend)=0 AND max(last_direct_wager)=414702
 AND max(last_direct_spend)=414707,'Coverage by address') FROM deposits;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'target_coverage' AS component,
        concat('btc-target-',threshold,'-',if(single,'single','multiple')) AS rule_id,
        'observed' AS evidence_status,if(single,'single_target','multiple_targets') AS time_basis,
        first_deposit AS first_height,last_deposit AS last_height,threshold,
        '../chain/all-address-coverage.csv' AS source,
        concat(deposits,' target outputs, ',unspent,' unspent and ',swept,' in known sweeps at block 762260. ',
                'Latest directly linked wager block ',coalesce(last_direct_wager::VARCHAR,'unknown'),
                '. Latest directly linked spend block ',coalesce(last_direct_spend::VARCHAR,'unknown'),
                '. These maxima were computed separately. Direct returns include possible refunds.') AS note
 FROM deposits JOIN targets USING(threshold);
