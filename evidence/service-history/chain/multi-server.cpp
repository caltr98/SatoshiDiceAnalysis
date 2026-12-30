#include "server.hpp"

void materialize(Work& w,const string& mode) {
    w.step("multi-inventory");
    if (mode=="scan") w.step("multi-inputs");
    w.step("multi-spends");
    if (mode=="scan" || mode=="outputs") w.step("multi-outputs");
    w.step("multi-check");
}

int main(int argc,char** argv) try {
    Work w;
    materialize(w,argc==2 ? argv[1] : "");
    w.show("FROM 'history/qa/bch-server-audit.csv'");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
