#pragma once

// Summed shared outputs cannot be treated as the return on each component.
inline constexpr char limit_returns[] = R"SQL(
CREATE TABLE payments AS
SELECT bet_txid,bet_vout,bet_date::DATE AS bet_day,block_height,
       settlement_height,threshold,dice_address,stake_sats,payout_txid,payout_sats,
       disposition,eligibility,target_inputs,recipient_outputs,principal_candidates,
       swept,after_endpoint,period,
       IF(lower(right(bet_txid,1)) IN ('0','2','4','6','8','a','c','e'),'discovery','check') AS sample_role,
       CASE WHEN stake_sats<100000 THEN 'below_100000'
            WHEN stake_sats<1000000 THEN '100000_to_999999'
            ELSE 'at_least_1000000' END AS band,
       CASE WHEN eligibility<>'eligible' THEN 'unattributed'
            WHEN payout_sats=stake_sats THEN 'principal'
            WHEN payout_sats=stake_sats-10000 THEN 'less_10000'
            WHEN payout_sats=stake_sats-50000 THEN 'less_50000'
            WHEN payout_sats>stake_sats THEN 'above_principal'
            ELSE 'other_below' END AS return_type
FROM outcomes;
)SQL";

inline constexpr char limit_checks[] = R"SQL(
SELECT CASE WHEN count(*)=4830565 AND count(DISTINCT (bet_txid,bet_vout))=4830565
             AND count(*) FILTER(eligibility='eligible')=4828612
             AND count(*) FILTER(swept)=323 AND count(DISTINCT payout_txid) FILTER(swept)=10
             AND count(*) FILTER(regexp_full_match(bet_txid,'[a-fA-F0-9]{64}'))=4830565
             AND count(*) FILTER(stake_sats>=0 AND bet_vout>=0 AND eligibility IS NOT NULL)=4830565
             AND count(*) FILTER(eligibility='eligible' AND payout_sats>0 AND target_inputs=1)=4828612
             AND count(*) FILTER(sample_role='discovery')>0 AND count(*) FILTER(sample_role='check')>0
             AND count(*) FILTER(eligibility='eligible' AND (swept OR after_endpoint))=0
       THEN true ELSE error('Single-output population or linkage changed') END
FROM payments;
SELECT CASE WHEN count(*)=4830565 AND count(DISTINCT p.threshold)=27
       THEN true ELSE error('Target address or threshold mismatch') END
FROM payments p JOIN rules r ON r.address=p.dice_address AND r.threshold=p.threshold;
)SQL";
