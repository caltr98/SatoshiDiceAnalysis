create temp table paid as select o.parent, o.vout, o.physical, o.addr, b.p payout
 from bets b join original o on b.spend_key=o.parent and b.txkey=o.tx and b.p=o.payout;
create view recycled as select parent,vout,payout,physical from paid;
