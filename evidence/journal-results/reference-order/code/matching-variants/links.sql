-- Count identical directed links using both output IDs. Count whole
-- retained sequences only if every position, including the last, agrees.
create macro histories(members,labels) as table
select m.rule,m.whole_key,m.position,m.id,d.decision='Keep' kept,
 lag(m.id) over(partition by m.rule,m.whole_key order by m.position) prev_id
from read_parquet(members) m left join read_parquet(labels) d using(rule,whole_key);
create temp table old_paths as from histories('original/@P@-members.parquet','original/@P@-decisions.parquet');
create temp table new_paths as from histories('@P@-members.parquet','@P@-decisions.parquet');
create temp table differences as
with joined as (
 select rule,id,a.prev_id x,b.prev_id y,coalesce(a.kept,false) old_keep,coalesce(b.kept,false) new_keep,
 a.whole_key old_root,b.whole_key new_root,a.position old_pos,b.position new_pos
 from old_paths a full join new_paths b using(rule,id)
)
select rule,count(x) old_links,count(y) new_links,countif(x=y) common_links,
 countif(old_keep) old_bets,countif(new_keep) new_bets,countif(old_keep and new_keep) common_bets,
 countif(old_keep and x is not null) old_kept_links,countif(new_keep and y is not null) new_kept_links,
 countif(old_keep and new_keep and x=y) common_kept_links,
 countif(old_keep and old_pos=1) old_streaks,countif(new_keep and new_pos=1) new_streaks
from joined group by rule;
select checked(count(*)=3 and countif(old_links<>a.links or new_links<>b.links or
 old_bets<>p.bets or new_bets<>q.bets or old_streaks<>p.streaks or new_streaks<>q.streaks
 or old_bets-old_streaks<>old_kept_links or new_bets-new_streaks<>new_kept_links)=0,'links')
from differences d join 'original/results/@S@-@C@-matches.csv' a using(rule)
join 'results/@S@-@C@-matches.csv' b using(rule)
join 'original/results/@S@-@C@-summary.csv' p using(rule) join 'results/@S@-@C@-summary.csv' q using(rule);
copy (
with same as (
 select rule,whole_key,bool_and(a.id is not distinct from b.id) identical
 from (from old_paths where kept) a full join (from new_paths where kept) b using(rule,whole_key,position)
 group by rule,whole_key
), n as (select rule,countif(identical) identical_streaks from same group by rule)
select d.*,n.identical_streaks from differences d join n using(rule) order by rule
) to 'results/@S@-@C@-links.csv' (header);
