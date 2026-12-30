INSERT INTO rules BY NAME
 SELECT address AS betting_address, 'menu_snapshot' AS component,
 concat('bch-menu-',strftime(captured,'%Y%m%d%H%M%S'),'-',address) AS rule_id,
 'documented' AS evidence_status,'snapshot' AS time_basis,
 captured AS valid_from_utc,captured AS valid_to_utc,roll_threshold AS threshold,
 multiplier AS advertised_multiplier,minimum_stake_sats,maximum_stake_sats,
 '../bch/bch-menu.csv' AS source,concat(source_url,' SHA-256 ',source_sha256) AS note
 FROM menus;

CREATE VIEW capped AS FROM cases WHERE game_status='recorded' AND overmax AND played_sats<sent_sats;
CREATE VIEW changes AS
 SELECT *,lag(captured) OVER w AS prior_time,lag(minimum_stake_sats) OVER w AS prior_min,
 lag(maximum_stake_sats) OVER w AS prior_max
 FROM menus WINDOW w AS (PARTITION BY address ORDER BY captured);

INSERT INTO rules BY NAME
 SELECT address AS betting_address,'minimum_change' AS component,concat('bch-minimum-',address) AS rule_id,
 'inferred' AS evidence_status,'limit_bracket' AS time_basis,prior_time AS valid_from_utc,
 captured AS valid_to_utc,minimum_stake_sats,'../bch/bch-menu.csv' AS source,
 concat('Earlier minimum ',prior_min,' satoshis. New minimum observed by the second capture.') AS note
 FROM changes WHERE prior_min<>minimum_stake_sats;

-- A capped game can narrow a maximum bracket independently of the minimum.
CREATE VIEW maxima AS
 SELECT m.*,c.game_id,c.game_time FROM changes m LEFT JOIN capped c
 ON m.address=c.address AND c.game_time>m.prior_time AND c.game_time<m.captured
 AND c.played_sats=m.maximum_stake_sats
 WHERE m.prior_max<>m.maximum_stake_sats
 QUALIFY row_number() OVER (PARTITION BY m.address,m.captured ORDER BY c.game_time,c.game_id)=1;
INSERT INTO rules BY NAME
 SELECT address AS betting_address,'maximum_change' AS component,concat('bch-maximum-',address) AS rule_id,
 'inferred' AS evidence_status,'limit_bracket' AS time_basis,prior_time AS valid_from_utc,
 coalesce(game_time,captured) AS valid_to_utc,maximum_stake_sats,'../bch/bch-menu.csv' AS source,
 concat('Earlier maximum ',prior_max,' satoshis. ',
 CASE WHEN game_id IS NULL THEN 'New maximum observed by the second capture.'
 ELSE concat('Game ',game_id,' shows this cap before the ',captured,' capture. See bch-cap-',game_id,'.') END) AS note
 FROM maxima;

INSERT INTO rules BY NAME
 SELECT address AS betting_address,'early_limits' AS component,concat('bch-early-',address) AS rule_id,
 'unresolved' AS evidence_status,'before_first_snapshot' AS time_basis,min(captured) AS valid_to_utc,
 '../bch/bch-menu.csv' AS source,
 'Earlier numeric limits are unknown. The endpoint is the first complete menu capture.' AS note
 FROM menus GROUP BY address;
INSERT INTO rules BY NAME
 SELECT address AS betting_address,'observed_cap' AS component,concat('bch-cap-',game_id) AS rule_id,
 'observed' AS evidence_status,'game_time' AS time_basis,game_time AS valid_from_utc,game_time AS valid_to_utc,
 block_height AS first_height,block_height AS last_height,operator_threshold AS threshold,
 played_sats AS maximum_stake_sats,'../bch/bch-exceptions.csv' AS source,
 concat('Game ',game_id,'. Sent ',sent_sats,', played ',played_sats,', excess ',excess_sats,' satoshis.') AS note
 FROM capped;
INSERT INTO rules BY NAME
 SELECT address AS betting_address,'limit_exception' AS component,concat('bch-limit-exception-',game_id) AS rule_id,
 CASE WHEN game_status='reported_error' THEN 'observed' ELSE 'unresolved' END AS evidence_status,
 'game_time' AS time_basis,game_time AS valid_from_utc,game_time AS valid_to_utc,
 block_height AS first_height,block_height AS last_height,'../bch/bch-exceptions.csv' AS source,
 concat('Game ',game_id,'. Sent ',sent_sats,' satoshis. ',
 coalesce(operator_error,concat('Archived bet ',reported_bet_sats,' satoshis with overmax=false and unknown refund.'))) AS note
 FROM cases WHERE game_status IN ('reported_error','amount_conflict');
