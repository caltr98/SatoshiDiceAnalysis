create view withdrawn as from 'withdrawn.parquet';
create temp table ref as
select rule,whole_key,position,id,actor
from 'reference_run/reference/BCH-members.parquet'
join 'reference_run/reference/BCH-decisions.parquet' using(rule,whole_key) where decision='Keep';
create temp table alt as
select rule,whole_key,position,id,actor
from '@P@-members.parquet' join '@P@-decisions.parquet' using(rule,whole_key) where decision='Keep';
select checked(count(*)=0,'removed bet survived') from alt semi join withdrawn using(id);

-- A changed result can extend to streaks without any removed bet.
create temp table changed as
select distinct rule,whole_key,actor
from ref full join alt using(rule,whole_key,position,actor,id)
where ref.id is null or alt.id is null;
select checked(count(*)=0,'unaffected actor changed') from changed anti join withdrawn using(actor);
create temp table comparison as
with exposure as (
 select rule,count(*) as directly_removed_bets,count(distinct whole_key) as directly_hit_streaks,
 count(distinct actor) as directly_hit_players from ref semi join withdrawn using(id) group by rule
), unchanged as (
 select rule,count(distinct whole_key) as identical_streaks from ref anti join changed using(rule,whole_key) group by rule
), changed_users as (
 select rule,count(distinct actor) as players_with_changed_histories from changed group by rule
)
select r.rule,coalesce(directly_removed_bets,0) directly_removed_bets,
 coalesce(directly_hit_streaks,0) directly_hit_streaks,coalesce(directly_hit_players,0) directly_hit_players,
 coalesce(players_with_changed_histories,0) players_with_changed_histories,
 identical_streaks,r.streaks-identical_streaks as lost_histories,a.streaks-identical_streaks as new_histories
from 'reference_run/results/reference-BCH-summary.csv' r join 'results/reference-BCH-summary.csv' a using(rule)
join unchanged using(rule) left join exposure using(rule) left join changed_users using(rule);
select checked(count(*)=3 and bool_and(lost_histories>=directly_hit_streaks and new_histories>=0
 and players_with_changed_histories>=directly_hit_players),'changed history coverage') from comparison;
copy (from comparison order by rule) to 'results/reference-BCH-stability.csv' (header);
