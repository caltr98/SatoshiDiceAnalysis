-- Resolve 365 of the 367 BCH wins labelled below_schedule_win (approved 18 Dec 2026).
-- Input: ledger/BCH.parquet of the run. Output: the same ledger with b, p, f, net and money_status set
-- for two groups; every other row and column is unchanged.
--   below_posted_multiplier (291): the payment is an exact multiple of the amount sent at a lower
--     multiplier (4 decimals, 1 sat). Stake = amount sent, no refund, payment = observed, net = payment - stake.
--   capped_stake_refund (74): the implied accepted stake (payment - sent) / (m - 1) is a multiple of
--     0.01 BCH (1 sat). Stake = that amount, refund = sent - stake, prize = payment - refund.
--   The remaining 2 stay unresolved.
CREATE TEMP TABLE src AS FROM '@IN@';
CREATE TEMP TABLE cls AS
SELECT bet_txid, bet_vout, d, d + cash_net AS paid,
       round(cash_net::DOUBLE * m_den / (m_num - m_den) / 1e6)::BIGINT * 1000000 AS b_round,
       abs(cash_net::DOUBLE * m_den / (m_num - m_den)
           - round(cash_net::DOUBLE * m_den / (m_num - m_den) / 1e6) * 1e6) <= 1 AS is_round,
       abs((d + cash_net) - (d * round((d + cash_net)::DOUBLE / d * 1e4)::BIGINT) // 10000) <= 1 AS exact4
FROM src WHERE money_status = 'below_schedule_win';
CREATE TEMP TABLE fix AS
SELECT bet_txid, bet_vout,
       CASE WHEN is_round THEN 'capped_stake_refund'
            WHEN exact4 THEN 'below_posted_multiplier' END AS new_status,
       CASE WHEN is_round THEN b_round WHEN exact4 THEN d END AS new_b,
       CASE WHEN is_round THEN d - b_round WHEN exact4 THEN 0 END AS new_f
FROM cls WHERE is_round OR exact4;
COPY (
  SELECT s.* REPLACE (
    coalesce(x.new_b, s.b) AS b,
    CASE WHEN x.new_b IS NULL THEN s.p ELSE s.d + s.cash_net - x.new_f END AS p,
    coalesce(x.new_f, s.f) AS f,
    CASE WHEN x.new_b IS NULL THEN s.net ELSE s.d + s.cash_net - x.new_f - x.new_b END AS net,
    coalesce(x.new_status, s.money_status) AS money_status)
  FROM src s LEFT JOIN fix x USING (bet_txid, bet_vout)
) TO '@OUT@' (FORMAT parquet, COMPRESSION zstd);
