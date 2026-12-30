CREATE OR REPLACE TEMP TABLE spends(bet_txid VARCHAR,bet_vout INTEGER,prev_sats BIGINT,spend_hash VARCHAR,spend_height INTEGER,spend_vin INTEGER);
CREATE OR REPLACE TEMP TABLE payouts(spend_hash VARCHAR,spend_height INTEGER,paid STRUCT(vout INTEGER,recipients VARCHAR[],sats BIGINT)[]);
CREATE OR REPLACE TEMP TABLE checked_files(source_file VARCHAR,first_height INTEGER,last_height INTEGER,blocks BIGINT,transactions BIGINT);
