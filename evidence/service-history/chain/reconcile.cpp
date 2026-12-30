#include "../driver.hpp"

void stage(History& h,const string& mode) {
    if (mode=="run") h.step("load");
    h.step("definitions");
    if (mode=="run" || mode=="validate") h.step("check");
    if (mode!="report") h.step("link");
    h.step("account");
}

int main(int argc,char** argv) try {
    History h("chain");
    string mode=argc==2 ? argv[1] : "";
    if (mode!="run" && mode!="validate" && mode!="report" && mode!="link") throw std::runtime_error("select stage");
    stage(h,mode);
    h.show("FROM 'history/chain/coverage.csv'");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
