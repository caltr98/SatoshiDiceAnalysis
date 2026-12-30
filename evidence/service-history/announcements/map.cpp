#include "../database.hpp"
#include "events.hpp"
#include "external.hpp"
#include "linked_checks.hpp"

// Keep the posting date, edit and time of effect separate. Data entered here are local citations.
constexpr char sources_sql[] = R"SQL(
CREATE MACRO checked(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
CREATE MACRO forum_tsv(f) AS TABLE FROM read_csv(f,header=true,delim='\t',quote='',all_varchar=true);
CREATE TEMP TABLE posts AS WITH all_posts AS (
 SELECT '77870' AS topic, post_no AS event_no, * FROM forum_tsv('announcements/cache/index.tsv')
 UNION ALL
 SELECT '5551174','B'||post_no,* FROM forum_tsv('announcements/cache/5551174.tsv')
)
SELECT *,strptime(posted,'%B %d, %Y, %I:%M:%S %p') AS dt,
       CASE WHEN uid IN ('116564','416847','12149','652407','56989','142358') THEN 'Operator'
            ELSE 'Community report' END AS source_type
FROM all_posts;
SELECT checked(count(*)=5447 AND count(DISTINCT msg)=5447 AND count(DISTINCT event_no)=5447
     AND count(*) FILTER(topic='77870' AND source_type='Operator')=758
     AND count(*) FILTER(topic='5551174' AND source_type='Operator')=12
     AND count(*) FILTER(dt IS NULL OR author IS NULL OR url IS NULL)=0,'Forum source coverage') FROM posts;
SELECT checked(count(*)=2 AND bool_and(lo=1 AND hi=n AND offsets=ceil(n/20)),
    'Missing forum page or post') FROM
   (SELECT topic,min(post_no::INT) AS lo,max(post_no::INT) AS hi,count(*) AS n,
       count(DISTINCT page_offset) AS offsets FROM posts GROUP BY topic);
)SQL";

string sql_literal(const string& s) {
    string escaped="'";
    for(char c:s) escaped+=c=='\''?"''":string(1,c);
    return escaped+"'";
}

string fields(const string& table,const string& data,int width) {
    return "CREATE TEMP TABLE "+table+" AS SELECT string_split(line,'|') AS f FROM "
        "unnest(string_split("+sql_literal(data)+",chr(10))) t(line) WHERE line<>'';"
        "SELECT checked(bool_and(len(f)="+std::to_string(width)+"),'Bad row in "+table+"') FROM "+table+";";
}

constexpr char entries[] = R"SQL(
SELECT checked(count(*)=count(DISTINCT f[1]) AND count(p.event_no)=count(*),'Invalid forum reference')
FROM notes n LEFT JOIN posts p ON p.event_no=n.f[1];
CREATE TEMP TABLE events AS
  SELECT strftime(p.dt,'%Y-%m-%d %H:%M:%S') AS posted_or_observed,p.edited AS last_edit,
         p.source_type,p.author,p.url,p.topic,p.post_no::INTEGER AS post_no,p.msg AS message_id,
         f[2] AS game,f[3] AS subject,nullif(f[4],'') AS earlier_practice,f[5] AS reported_or_observed,
         nullif(f[6],'') AS applicability, f[7] AS evidence_and_limits,NULL::VARCHAR AS capture_sha256
   FROM notes n JOIN posts p ON p.event_no=n.f[1]
  UNION ALL
  SELECT f[1],nullif(f[2],''),f[3],f[4],f[5],NULL,NULL,NULL,
         f[6],f[7],nullif(f[8],''),f[9],nullif(f[10],''),f[11],NULL
  FROM other;
)SQL";

constexpr char menus[] = R"SQL(
CREATE VIEW rules AS FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/rule_observations.parquet';
CREATE TEMP TABLE snapshots AS
SELECT coalesce(strptime(observed_at_wayback,'%Y%m%d%H%M%S'),live_captured_at_utc::TIMESTAMPTZ::TIMESTAMP) AS dt,
       if(is_live_capture,source_url,'https://web.archive.org/web/'||observed_at_wayback||'id_/'||source_url) AS url,
       source_sha256,count(DISTINCT base58_address) AS n,count(*) AS rows_seen,
       min(minimum_stake_sats) AS min_stake,max(minimum_stake_sats) AS highest_min,
       string_agg(roll_threshold::VARCHAR||' @ '||multiplier_decimal||'x up to '||maximum_stake_sats,
         ', ' ORDER BY multiplier_decimal::DOUBLE DESC) AS terms
FROM rules GROUP BY ALL;
SELECT checked(count(*)=12 AND bool_and(n=11 AND rows_seen=11 AND min_stake=highest_min),
               'Incomplete rule snapshot') FROM snapshots;
SELECT checked(count(*)=11 AND bool_and(a.minimum_stake_sats=10*b.minimum_stake_sats
 AND a.maximum_stake_sats=10*b.maximum_stake_sats AND a.roll_threshold=b.roll_threshold
 AND a.multiplier_decimal=b.multiplier_decimal),'Stake limit comparison')
FROM rules a JOIN rules b USING(base58_address)
WHERE a.observed_at_wayback='20200324001220' AND b.observed_at_wayback='20200624015250';
SELECT checked(count(*)=11 AND bool_and(a.roll_threshold>b.roll_threshold AND a.multiplier_decimal=b.multiplier_decimal
 AND a.minimum_stake_sats=b.minimum_stake_sats AND a.maximum_stake_sats=b.maximum_stake_sats),
             'Winning threshold comparison')
FROM rules a JOIN rules b USING(base58_address)
WHERE a.observed_at_wayback='20210625160249' AND b.observed_at_wayback='20211031151837';
INSERT INTO events
 SELECT strftime(dt,'%Y-%m-%d %H:%M:%S'),NULL,'Rule snapshot','SatoshiDice',url,NULL,NULL,NULL,
   'BCH','Eleven-address menu',NULL,'Minimum '||min_stake||' satoshis. Each threshold @ multiplier up to maximum in satoshis. '||terms,
   'Capture time only','The threshold uses a strict less-than comparison. Use the first-party game records to bracket changes.',source_sha256
 FROM snapshots;
)SQL";

constexpr char save[] = R"SQL(
SELECT checked(bool_and(try_cast(posted_or_observed AS TIMESTAMP) IS NOT NULL AND source_type<>'' AND url<>''
   AND author<>'' AND game<>'' AND subject<>'' AND reported_or_observed<>'' AND evidence_and_limits<>'')
   AND count(*)=count(DISTINCT (url,posted_or_observed,subject)), 'Invalid or duplicate chronology') FROM events;
COPY (SELECT * FROM events ORDER BY posted_or_observed,game,subject)
  TO 'announcements/announcements.csv' (FORMAT CSV,HEADER);
SELECT checked(count(*)=(SELECT count(*) FROM events),'CSV length') FROM
  read_csv('announcements/announcements.csv',header=true,all_varchar=true);
)SQL";

void map_sources(Database& db) {
    db.run(sources_sql);
    db.run(fields("notes",forum_events,7));
    db.run(fields("other",other_events,11));
    db.run(string(entries)+menus);
}

void build() {
    Database db;
    map_sources(db);
    verify_games(db);
    db.run(save);
    db.show("SELECT source_type,count(*) AS entries FROM events GROUP BY 1 ORDER BY 1");
}

int main() try {
    build();
    return 0;
} catch(const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
