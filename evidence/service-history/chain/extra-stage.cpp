#include "server.hpp"

int main(int argc,char** argv) try {
    Work w;
    if (argc==2 && string(argv[1])=="load") w.step("load");
    w.step("extra-stage");
    w.show("SELECT cohort,link_status,count(*) FROM 'history/chain/fullchain-stage.parquet' GROUP BY ALL ORDER BY ALL");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
