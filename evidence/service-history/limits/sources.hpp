#pragma once
#include "../../evidence.hpp"

inline constexpr char limit_sources[] = R"SQL(
CREATE VIEW games AS FROM '../../SatoshiDiceAnalysis/evidence/combined-analysis/combined-dice-chances.parquet' WHERE chain_id='BTC';
CREATE VIEW menu AS FROM '../../SatoshiDiceAnalysis/research_indicators/results/audit/p1/source/dice_chances.parquet';
CREATE VIEW outcomes AS FROM 'outcomes.parquet';
CREATE TABLE citations AS
SELECT post_no::BIGINT AS post_no,author,edited,url,body,
       strptime(posted,'%B %d, %Y, %I:%M:%S %p') AS observed_at,
       IF(author IN ('evoorhees','fireduck','SatoshiDICE_Kat','SatoshiDICE_PR','Randian Hero','SDice_CTO'),
          'operator','community') AS source_type
FROM read_csv('announcements/cache/index.tsv',delim='\t',header=true,quote='',all_varchar=true)
WHERE post_no::BIGINT IN (SELECT post_no FROM 'history/limits/forum_evidence.csv');
)SQL";

inline constexpr char limit_documents[] = R"SQL(
CREATE TABLE notices AS
SELECT observed_at,threshold,r.address AS dice_address,f.min_sats,f.max_sats,
       source_type,url,post_no,f.note,subject,author,edited
FROM 'history/limits/forum_evidence.csv' f JOIN citations USING(post_no)
LEFT JOIN rules r USING(threshold);

CREATE TABLE snapshots AS
SELECT observed_at,threshold,dice_address,min_sats,max_sats,source_type,url,post_no,note
FROM notices WHERE min_sats IS NOT NULL OR max_sats IS NOT NULL
UNION ALL
SELECT TIMESTAMP '2013-01-18 13:33:55',threshold,address,menu_min_sats,menu_max_sats,
       'archived_menu','https://web.archive.org/web/20130118133355id_/http://satoshidice.com/Bets.php',
       NULL,'Displayed limits at capture.'
FROM rules;

CREATE VIEW addresses_mentioned AS
SELECT n.observed_at,n.source_type,n.post_no,n.url,r.threshold,r.address AS dice_address
FROM notices n JOIN citations c USING(post_no) CROSS JOIN rules r
WHERE n.subject='address_list' AND contains(c.body,r.address);

SELECT CASE WHEN count(*)=51 AND count(DISTINCT (post_no,threshold))=51
             AND count(*) FILTER(threshold IS NOT NULL AND dice_address IS NULL)=0
       THEN true ELSE error('Incomplete or duplicate citations') END FROM notices;
SELECT CASE WHEN count(*)=27 THEN true ELSE error('Player list differs from menu') END FROM addresses_mentioned;
SELECT CASE WHEN count(*)=37 AND count(*) FILTER(source_type='archived_menu')=27
             AND count(*) FILTER(max_sats<0)=2
             AND count(*) FILTER(source_type='archived_menu' AND min_sats=1000000 AND max_sats>=min_sats)=27
       THEN true ELSE error('Incomplete limits') END FROM snapshots;
SELECT CASE WHEN count(*)=10 AND bool_and(contains(c.body,regexp_replace(printf('%.4f',max_sats/100000000), '0+$','')))
             AND bool_and(min_sats IS NULL OR contains(c.body,printf('%.4f',min_sats/100000000)))
             AND bool_and(min_sats IS NULL OR contains(c.body,s.dice_address))
       THEN true ELSE error('Copied stake limit or address not found in forum source') END
FROM snapshots s JOIN citations c USING(post_no);
)SQL";
