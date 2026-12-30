#include "server.hpp"
#include "roll_native.hpp"

int main() try {
    Work w; w.install(install_roll);
    w.step("confirm-clocks");
    w.show("FROM 'history/qa/btc-date-pairs.csv' WHERE cohort='reversal'");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
