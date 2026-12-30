#include "../driver.hpp"

int main(int argc,char** argv) try {
    History h("register"); h.step("clock-source");
    if (argc==1 || string(argv[1])=="blocks") h.step("clock-blocks");
    if (argc==1 || string(argv[1])=="markers") h.step("clock-markers");
    h.show("SELECT time_source,component,discovery,count(*) AS runs FROM 'history/register/btc-runs.csv' GROUP BY ALL");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
