#include "server.hpp"

int main(int argc,char** argv) try {
    Work w; w.step("cash-requests");
    if (argc==2 && string(argv[1])=="scan") w.step("cash-scans");
    w.step("cash-analysis");
    w.show("FROM 'history/qa/bch-june-checks.csv'");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
