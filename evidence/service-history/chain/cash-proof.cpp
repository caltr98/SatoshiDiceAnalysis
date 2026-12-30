#include "server.hpp"
#include "cash-canonical.hpp"

void prove(Work& w,const string& mode) {
    w.step("proof-references");
    if (mode=="addresses") return;
    w.step("proof-chain");
    if (mode=="chain") return;
    w.step("proof-games"); w.step("proof-overlap");
}

int main(int argc,char** argv) try {
    bch_address::verify();
    Work w; w.install(cash_sql::install);
    prove(w,argc==2 ? argv[1] : "");
    w.show("SELECT count(*) AS tested_address_pairs FROM pairs");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
