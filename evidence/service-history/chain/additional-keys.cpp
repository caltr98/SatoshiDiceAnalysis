#include "../driver.hpp"

int main() try {
    History h("chain");
    h.step("additional-keys");
    h.show("SELECT cohort,count(*) AS n FROM 'history/chain/additional-keys.parquet' GROUP BY ALL");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
