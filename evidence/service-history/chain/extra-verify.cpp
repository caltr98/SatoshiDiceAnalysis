#include "server.hpp"
#include "roll_native.hpp"
#include "../payouts/masks.hpp"

void crosscheck(Work& w) {
    history::unit_payments(); history::unit_bounds(); history::unit_floats();
    w.install(history::install);
    w.install(install_roll);
    w.step("extra-evidence");
}

int main(int argc,char** argv) try {
    Work w;
    if (argc==2 && string(argv[1])=="compute") crosscheck(w);
    w.step("extra-report");
    w.show("FROM 'history/chain/fullchain-totals.csv'");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
