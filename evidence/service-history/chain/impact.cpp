#include "server.hpp"
#include "roll_native.hpp"

int main() try {
    Work w; w.install(install_roll);
    w.step("impact");
    w.step("roll-comparison");
    w.show("FROM 'history/qa/btc-previously-accepted.csv'");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
