#include "../driver.hpp"

int main() try {
    History h("chain");
    h.step("public-transfers");
    h.show("FROM 'history/chain/public-transfers.csv'");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
