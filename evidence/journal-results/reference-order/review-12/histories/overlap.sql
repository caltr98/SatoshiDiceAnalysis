-- A whole history is identical if both lengths and every ordered token agree.
create temp table common as
select a.rule first_rule,b.rule second_rule,a.whole_key first_key,b.whole_key second_key,
 count(*) as shared,bool_and(a.position=b.position) as aligned
from members a join members b on a.token=b.token and a.rule<b.rule group by all;
create temp table overlap as
select first_rule,second_rule,sum(shared) as shared_bets,
 count(distinct first_key) as first_streaks_touching,count(distinct second_key) as second_streaks_touching,
 countif(aligned and shared=a.n and shared=b.n) as identical_streaks,
 sum(if(aligned and shared=a.n and shared=b.n,shared,0)) as identical_bets
from common c join kept a on a.rule=first_rule and a.whole_key=first_key
 join kept b on b.rule=second_rule and b.whole_key=second_key group by all;
select checked(count(*)=3 and countif(identical_bets>shared_bets)=0,'strategy pair counts') from overlap;
select checked(count(*)=2 and bool_and(o.shared_bets=f.bets),'published Flat comparison')
from overlap o join '../../journal-matching/code/@C@-flat-overlap.csv' f on o.first_rule=1 and o.second_rule=f.rule and f.shared_flat;
copy (from overlap order by 1,2) to 'results/@C@-overlap.csv' (header);
