#include "server.hpp"

void validation(Work& w) {
    w.step("validation-basis");
    w.step("validation-clocks");
    w.step("validation-issues");
    w.step("validation-unified");
}

int main() try {
    Work w;
    validation(w);
    w.show("FROM 'history/qa/btc-holdout-totals.csv'");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
