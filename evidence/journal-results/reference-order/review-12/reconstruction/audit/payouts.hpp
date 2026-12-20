#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <limits>

using Sat = std::int64_t;
struct Gross {
    Sat floor;
    Sat nearest;
    Sat ceiling;
    bool tie;
};

inline Gross payout(Sat stake, Sat numerator, Sat denominator) {
    if (stake < 0 || denominator <= 0 || numerator <= 0) throw std::invalid_argument("Invalid schedule");
    if (stake > std::numeric_limits<Sat>::max()/numerator) throw std::overflow_error("Payout overflow");
    Sat amount = stake*numerator/denominator;
    Sat remainder = stake*numerator%denominator;
    return {amount,amount+(2*remainder>=denominator),amount+(remainder!=0),2*remainder==denominator};
}

inline Gross historical_model(Sat stake, Sat threshold) {
    // p*m + (1-p)*0.005 = 0.981, with p = threshold / 65536.
    return payout(stake,5*threshold+976LL*65536,1000*threshold);
}

inline bool loss_payment(Sat amount, Sat gross_loss, Sat fee, Sat minimum) {
    return amount==std::max(minimum,gross_loss-fee);
}

// A transfer can support more than one interpretation. Never break ties by consulting the roll.
enum Evidence : Sat { win = 1, loss = 2, refund = 4 };
inline Sat possible_labels(Sat stake, Sat paid, Sat expected, Sat lost, Sat fee) {
    if (stake<=0 || paid<=0) return 0;
    bool wins = paid+fee >= expected;
    bool loses = loss_payment(paid,lost,fee,1) || loss_payment(paid,lost,fee,5460);
    bool returns_stake = paid+fee == stake;
    return wins*win + loses*loss + returns_stake*refund;
}

inline void require(bool test, const char* cause) {
    if (!test) throw std::logic_error(cause);
}

inline void verify_amounts() {
    auto last = historical_model(10915276,48000);
    require(last.floor==14589894+10000 && last.ceiling==14599895,"Last winning payment");
    require(payout(10915276,1338,1000).floor==14604639,"Advertised multiplier");
    require(historical_model(1100000,64000).floor==1094866+10000,"High-chance payment");
    require(payout(100,1,200).tie && payout(100,1,200).nearest==1,"Half satoshi");
}

inline void verify_labels() {
    require(possible_labels(1000000,1947000,1957000,5000,10000)==win,"Inclusive lower bound");
    require(possible_labels(1000000,1946999,1957000,5000,10000)==0,"Below is not a loss");
    require(possible_labels(1000000,3914000,1957000,5000,0)==win,"No upper limit");
    require(possible_labels(5000000,15000,9785000,25000,10000)==loss,"Observed loss");
    require(possible_labels(10000,0,10044,50,10000)==0,"No transfer");
}

inline void verify_overlaps() {
    require(possible_labels(1000000,990000,1957000,5000,10000)==refund,"Reimbursement");
    require(possible_labels(1000000,1,1957000,5000,50000)==loss,"Minimum one");
    require(possible_labels(1000000,5460,1957000,5000,10000)==loss,"Minimum 5460");
    require(possible_labels(10000,5460,10044,50,10000)==(win|loss),"Competing loss");
    require(possible_labels(5460,5460,10685,27,0)==(loss|refund),"Competing refund");
}
