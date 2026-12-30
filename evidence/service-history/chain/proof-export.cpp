#include "../driver.hpp"

int main(int argc,char** argv) try {
    History h("chain");
    string phase=argc==2 ? argv[1] : "";
    if (phase=="keys") h.step("proof-keys");
    else if (phase=="games") {h.step("proof-source"); h.step("proof-reservations");}
    else throw std::runtime_error("Specify keys or games");
} catch (const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
