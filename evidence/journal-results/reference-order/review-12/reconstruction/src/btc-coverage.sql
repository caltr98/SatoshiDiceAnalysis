COPY (
 SELECT primary_rule, primary_support,on_original_clock,primary_match,secondary_match,
 count(*) deposits,countif(payment_win IS NOT NULL) per_return,countif(roll_conflict) opp,
 countif(below_increased_minimum AND payment_win IS NOT NULL) low,
 countif(outside_snapshot AND payment_win IS NOT NULL) snapshot_exc,
 countif(unavailable AND payment_win IS NOT NULL) suspended,
 min(bet_height) start_h,max(bet_height) end_h
 FROM labelled WHERE direct GROUP BY ALL ORDER BY start_h
) TO 'qa/BTC-schedule-coverage.csv' (HEADER);
