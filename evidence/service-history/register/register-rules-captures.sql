-- The operator's Transaction Fees paragraph specifies a payment only when the net is nonpositive.
-- A fallback for that case is not an unconditional minimum. Keep minimum_return_sats empty.
CREATE TABLE fallback_terms AS
 SELECT *,strptime(capture,'%Y%m%d%H%M%S') AS capture_utc,
        concat('https://web.archive.org/web/',capture,'id_/',site) AS url
 FROM (VALUES
   ('20130511025154','http://satoshidice.com/',50000,1),
   ('20130515120944','http://www.satoshidice.com/',50000,1),
   ('20130527063225','http://satoshidice.com/',50000,5430),
   ('20130618203838','http://satoshidice.com/',50000,5430),
   ('20130627110730','http://satoshidice.com/',50000,5430),
   ('20141014051854','https://classic.satoshidice.com/',10000,5430)
 ) AS t(capture,site,deduction,fallback);
INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,'published_fallback' AS component,concat('btc-fallback-',capture) AS rule_id,
        'documented' AS evidence_status,'snapshot' AS time_basis,capture_utc AS valid_from_utc,
        capture_utc AS valid_to_utc,'1/200' AS loss_return_rate,deduction AS payout_deduction_sats,
        url AS source,
        concat('Transaction Fees. The displayed fallback was ',fallback,if(fallback=1,' satoshi',' satoshis'),
               ' if deducting ',deduction,' satoshis from the win or loss payment left zero or less. ',
               'The clause says nothing about a small positive remainder. The date identifies the capture.') AS note
 FROM fallback_terms;

-- Four losing entries in the Classic game table identify both transactions.
-- The displayed time is preserved verbatim. It does not timestamp a rule change.
CREATE TABLE classic_losses AS
 SELECT *,stake_sats//200-deduction AS net_sats,
        if(net_sats<=0,fallback,net_sats) AS published_sats
 FROM (VALUES
  ('2014-10-14 02:30:48.0',32000,2300000,61816,5460,
   '211230249ac0354a0304c17669b191fcfd7d2781f0ef58f308ebd5e404acb2a0',
   'c787bc844d6093b94a3210576a8edbbe6cd2696535ea3d736ea4d0a748c77a2b'),
  ('2014-10-14 00:55:39.0',32768,2537040,42404,5460,
   '0e0bb2c59e0e7cef48fe69cc8b53e05c70882e0ed81d428a3d9744742fe5b641',
   '5a9ef53ccb60eea7cf9a2b5950406ab6a92ae9d4fc70d5e7e9c863765e763e10'),
  ('2014-10-14 00:46:50.0',32000,2200000,58949,5460,
   'b0ff0a97d1fbfcd2c80b9350877dd103ee61105b38a0742caa098b589d5380a3',
   '4cf5aae7810a7773b2e6c18f7af472e46fb791e2fe0ec742b46be5940645ced2'),
  ('2014-10-14 00:40:40.0',1500,1000000,29468,5460,
   '694d5eee52d3301525e72441693956c2e44f2440f4d1e7e8994047b71fb99b3e',
   '862858890aca3acc7c42d6cd3f320e2f5c3803c9a5d398e1da5431ee112ef3c1')
 ) AS t(display_stamp,threshold,stake_sats,roll,returned_sats,deposit_txid,spend_txid)
 JOIN fallback_terms ON capture='20141014051854';

SELECT check_rule(count(*)=4 AND count(DISTINCT deposit_txid)=4 AND count(DISTINCT spend_txid)=4
 AND bool_and(regexp_full_match(deposit_txid,'[0-9a-f]{64}') AND regexp_full_match(spend_txid,'[0-9a-f]{64}'))
 AND bool_and(roll>=threshold AND returned_sats=5460 AND published_sats<>returned_sats)
 AND countif(stake_sats=2300000 AND net_sats=1500 AND published_sats=1500)=1
 AND countif(stake_sats=1000000 AND net_sats=-5000 AND published_sats=5430)=1,
 'Classic game table versus posted fallback') FROM classic_losses;

INSERT INTO rules BY NAME
 SELECT 'BTC' AS chain,address AS betting_address,'published_loss' AS component,
        concat('btc-game-',deposit_txid) AS rule_id,'observed' AS evidence_status,
        'snapshot' AS time_basis,capture_utc AS valid_from_utc,capture_utc AS valid_to_utc,
        threshold,url AS source,
        concat('Classic table ',display_stamp,'. Stake ',stake_sats,' satoshis, roll ',roll,
               ', LOSE, returned ',returned_sats,' satoshis. The displayed loss formula gives ',net_sats,
               ' satoshis after truncation and deduction. ',
               if(net_sats<=0,concat('The stated fallback is ',fallback,' satoshis. '),
                  'A positive remainder falls outside the stated fallback. '),
               'Deposit ',deposit_txid,'. Spend ',spend_txid,'.') AS note
 FROM classic_losses JOIN targets USING(threshold);
