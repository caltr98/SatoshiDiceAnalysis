#include "server.hpp"

int main() try {
    Work w;
    w.step("confirm-btc");
    w.step("confirm-early");
    w.show("FROM 'history/qa/bch-early-keys.csv'");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
