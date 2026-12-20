create temp table invariant_steps as
select i.actor,s.rule,s.root,s.token from 'bounds/BCH/steps.csv' s
join 'bounds/BCH/index.parquet' i on i.token=s.token and (i.game=0)=(s.rule<>1)
where s.whole=1;
select checked(count(*)=(select count(*) from 'bounds/BCH/steps.csv' where whole=1),'incomplete index') from invariant_steps;
create temp table matches as
select i.actor,i.rule,i.root,min(m.whole_key) as ref_key,count(*) as steps,count(distinct i.token) as distinct_steps,
count(m.whole_key) as matched,count(distinct m.whole_key) as groups_matched,min(m.length) as n,max(m.gaps) as gaps
from invariant_steps i left join 'strategy/BCH-members.parquet' m using(actor,rule,token)
group by i.actor,i.rule,i.root;
select checked(countif(steps<>distinct_steps or steps<>matched or groups_matched<>1 or steps<>n)=0
 and sum(steps)=(select count(*) from invariant_steps),'exact membership') from matches;
select checked(count(*)=394147 and countif(m.root is null or c.n is null or m.steps<>c.n)=0,'checked sets')
from (from matches where gaps=0) m full join 'bounds/BCH/checked.parquet' c using(actor,rule,ref_key);
select checked(count(*)=26 and sum(a.sats)=138625000 and count(distinct (a.tx,a.vout))=26
and countif(l.p is distinct from a.sats or l.payout_txid=a.tx or l.observed_net-l.cash_net is distinct from a.sats)=0,'extra transfers')
from 'payments/additional.parquet' a left join 'ledger/BCH.parquet' l using(bet_txid,bet_vout);
select checked(count(*)=10 and sum(d)=750000 and sum(combined_sats)=2809500 and sum(observed_net)=2059500
 and countif(not executed or y is distinct from true or b is not null or p is not null or net is not null)=0,'off-schedule wins')
from 'ledger/BCH.parquet' where money_status='unsplit_chain_return';
select checked(count(*)=(select sum(streaks) from 'qa/BTC-raises.csv')
and sum(stake)=(select sum(wagered_sats) from 'qa/BTC-raises.csv')
and sum(net)=(select sum(net_sats) from 'qa/BTC-raises.csv')
and countif(net>0)=(select sum(ahead) from 'qa/BTC-raises.csv'),'BTC raise totals')
from 'strategy/BTC-kept.parquet' where rule=2;
select checked(count(*)=(select sum(streaks) from 'qa/BCH-raises.csv')
and sum(stake)=(select sum(wagered_sats) from 'qa/BCH-raises.csv')
and sum(net)=(select sum(net_sats) from 'qa/BCH-raises.csv')
and countif(net>0)=(select sum(ahead) from 'qa/BCH-raises.csv'),'BCH raise totals')
from 'strategy/BCH-kept.parquet' where rule=2;
