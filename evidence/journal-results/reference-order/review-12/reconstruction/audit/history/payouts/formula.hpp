#pragma once
#include "../../native.hpp"

namespace history {
using Mask = std::int64_t;
struct Ratio { Sat n,d; };
struct FloatWins { double simple, expanded; };

struct Schedule {
    Sat coefficient,constant,loss_n,loss_d,fee,minimum;
    double edge;
};

// Except for 65000/T, gross multipliers have form (coefficient/p + constant) / 1000.
constexpr std::array<Schedule,10> rates={{
    {0, 0,268,65536,0,1,0},
    {990,0,1,200,0,1,.01},
    {975,10,1,100,50000,1,.015},
    {980,5,1,200,50000,1,.015},
    {965,5,1,200,50000,1,.030},
    {976,5,1,200,50000,1,.019},
    {976,5,1,200,0,1,.019},
    {976,5,1,200,0,5430,.019},
    {976,5,1,200,0,5460,.019},
    {976,5,1,200,10000,5460,.019}
}};

inline Ratio standard(const Schedule& s,Sat t) {
    if (!s.coefficient) return {65000,t};
    return {s.coefficient*65536 + s.constant*t,1000*t};
}

inline Ratio gross(const Schedule& s,Sat t) {
    return t==1 ? Ratio{64000,1} : standard(s,t);
}

// Retain the two operation orders. Reassociation changes truncation at whole-satoshi ties.
inline FloatWins floating(const Schedule& s,Sat t) {
    if (t==1) return {64000.,64000.};
    if (!s.coefficient) return {65000./t,65000./t};
    double p=t/65536., loss=s.constant/1000.;
    double simple=loss+(s.coefficient/1000.)/p;
    return {simple,((1.-s.edge)-loss*(1.-p))/p};
}

struct EvidenceBits {
    Mask wf{},wn{},wc{},wb{},lf{},ln{},lc{},refund{},wa{},wg{},ld{},normal{};
};
struct Payment { Sat stake,paid,t; };

inline void win_bits(EvidenceBits& m,Mask bit,Sat returned,const Gross& value) {
    if (returned==value.floor) m.wf|=bit;
    if (returned==value.nearest) m.wn|=bit;
    if (returned==value.ceiling) m.wc|=bit;
    if (returned>=value.floor) m.wb|=bit;
}

inline void loss_bits(EvidenceBits& m,Mask bit,const Payment& x,const Schedule& s) {
    auto g=payout(x.stake,s.loss_n,s.loss_d);
    if (loss_payment(x.paid,g.floor,s.fee,s.minimum)) m.lf|=bit;
    if (loss_payment(x.paid,g.nearest,s.fee,s.minimum)) m.ln|=bit;
    if (loss_payment(x.paid,g.ceiling,s.fee,s.minimum)) m.lc|=bit;
}

inline void floating_bits(EvidenceBits& m,Mask bit,const Payment& x,const Schedule& s) {
    auto f=floating(s,x.t);
    double b=static_cast<double>(x.stake), loss=static_cast<double>(s.loss_n)/s.loss_d;
    if (x.paid+s.fee==static_cast<Sat>(b*f.simple)) m.wa|=bit;
    if (x.paid+s.fee==static_cast<Sat>(b*f.expanded)) m.wg|=bit;
    if (loss_payment(x.paid,static_cast<Sat>(b*loss),s.fee,s.minimum)) m.ld|=bit;
}

inline void alternative(EvidenceBits& m,Mask bit,const Payment& x,const Schedule& s) {
    if (x.paid+s.fee==x.stake) m.refund|=bit;
    auto ratio=standard(s,x.t);
    if (x.paid+s.fee==payout(x.stake,ratio.n,ratio.d).floor) m.normal|=bit;
}

inline void compare(EvidenceBits& m,const Payment& x,size_t i) {
    const auto& s=rates.at(i); Mask bit=Mask(1)<<i;
    auto ratio=gross(s,x.t);
    win_bits(m,bit,x.paid+s.fee,payout(x.stake,ratio.n,ratio.d));
    loss_bits(m,bit,x,s); floating_bits(m,bit,x,s);
    alternative(m,bit,x,s);
}

inline EvidenceBits matches(const Payment& x) {
    require(x.stake>0 && x.paid>0 && x.t>0 && x.t<65536,"out of range payment");
    EvidenceBits m;
    for (size_t i=0;i<rates.size();++i) compare(m,x,i);
    return m;
}

inline void unit_payments() {
    require(matches({10915276,14589894,48000}).wf==512,"endpoint win");
    require(matches({1000000,5430,32000}).lf==128,"5430 floor");
    require(matches({1000000,5460,32000}).lf==768,"two 5460 floors");
    require(matches({1000000,5000,32000}).lf==66,"two proportional alternatives");
    require(matches({1000000,4089,32000}).lf==1,"earliest loss");
}

inline void unit_bounds() {
    auto late=matches({1000000,1957000,32768});
    require(late.wf==448 && (late.wb&448)==448,"shared gross multiplier");
    require(matches({1000000,3914001,32768}).wb==1023,"no upper cap");
    require(matches({1000000,990000,32768}).refund==512,"principal less 10000");
    require(matches({1000000,954424,64000}).wf==32,"net winning return below principal");
}

inline void unit_floats() {
    auto a=matches({1000000,1962039,32000});
    require((a.wg&8) && !(a.wf&8),"non-associative 1.5% example");
    require((matches({1000000,1915000,32768}).wg&8)!=0,"expanded expression");
    require((matches({1000000,1907000,32768}).wa&32)==0,"simplified expression");
    require(matches({1000000,65000000000LL,1}).normal==1,"one chance exception");
}
}
