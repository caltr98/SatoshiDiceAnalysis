#include "../driver.hpp"

void assemble(History& h,const string& mode) {
    h.step("btc-input");
    if (mode=="run") h.step("btc-link");
    if (mode=="run" || mode=="attach") h.step("btc-attach");
    h.step("btc-evidence");
}

int main(int argc,char** argv) try {
    History h("register");
    string mode=argc==2 ? argv[1] : "";
    if (mode!="run" && mode!="attach" && mode!="check") throw std::runtime_error("Specify run, attach or check");
    assemble(h,mode);
    h.show("SELECT payment_class,count(*) AS n,count(independent_win) AS rolls,countif(payment_win<>independent_win) AS conflicts FROM facts GROUP BY ALL");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
