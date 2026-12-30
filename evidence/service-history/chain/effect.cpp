#include "server.hpp"

void compare(Work& w) {
    w.step("effect-amounts");
    w.step("effect-clock");
    w.step("effect-groups");
}

int main() try {
    Work w;
    compare(w);
    w.show("FROM 'history/qa/btc-paired-clocks.csv' WHERE NOT discovery");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
