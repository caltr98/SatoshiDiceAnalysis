#include "../driver.hpp"

int main(int argc,char** argv) try {
    History h("qa");
    string phase=argc==2 ? argv[1] : "";
    if (phase!="btc" && phase!="bch") throw std::runtime_error("Specify btc or bch");
    h.step("check-"+phase);
    h.show("FROM 'history/qa/checked-"+phase+".csv' ORDER BY item");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
