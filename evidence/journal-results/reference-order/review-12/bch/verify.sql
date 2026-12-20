create macro require(ok,msg) as if(coalesce(ok,false),true,error(msg));
create view v as from 'results/validation.csv';
create view p as from 'results/blind.csv';
create view c as from 'results/census.csv';
select require(sum(outputs)=4504944 and sum(outputs) filter(executed)=4372840
 and sum(outputs) filter(status='blockchain_loss')=1084670,'BCH population') from c;
select require(count(*)=11 and count(yr)=10 and sum(games)=48902
 and bool_and(games=wins+losses and games=correct_win+correct_loss+false_win+false_loss+abstentions)
 and sum(false_loss)=14 and sum(false_win)=0,'annual coverage') from v;
select require(count(*)=10 and bool_and(a.n=v.games and a.w=v.correct_win and a.l=v.correct_loss
 and a.fw=v.false_win and a.fl=v.false_loss),'recompute blind predictions') from (
 select yr,sum(outputs) n,
 coalesce(sum(outputs) filter(prediction='win' and operator_win),0) w,
 coalesce(sum(outputs) filter(prediction='loss' and not operator_win),0) l,
 coalesce(sum(outputs) filter(prediction='win' and not operator_win),0) fw,
 coalesce(sum(outputs) filter(prediction='loss' and operator_win),0) fl
 from p where recorded group by yr) a join v using(yr);
select require(sum(outputs)=1748141 and sum(outputs) filter(recorded)=24451,'single census') from p;
select require(sum(outputs)=1084670 and sum(outputs) filter(zero_wallet_return)=1065425
 and sum(outputs) filter(not zero_remaining)=19244 and sum(known_stakes)=1084669
 and bool_and(zero_remaining or group_balances),'pooled evidence') from 'results/loss-evidence.csv';
select require(sum(outputs)=1084670 and sum(bad_spend)=0 and bool_and(disposition='accepted'
 and not ledger_win and separate_status='none'),'inferred loss eligibility') from 'results/inferred.csv';
select require(sum(games)=1534 and sum(games) filter(not recorded)=1530 and max(delay)=124313
 and sum(confirmed_outputs)=sum(games),'separate outputs') from 'results/separate-evidence.csv';
select require(sum(games)=1535 and sum(with_outpoint)=1535 and max(delay_blocks)=124313,
 'separate outputs including recorded multi') from 'results/delays.csv';
select require(sum(outputs) filter(status='confirmed_separate' and prediction='loss')=1526
 and sum(outputs) filter(status='operator_single' and y and prediction='loss')=7,
 'limitations of direct payments') from 'results/comparison.csv';
