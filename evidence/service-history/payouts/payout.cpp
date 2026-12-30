#include "masks.hpp"

void execute(const string& mode) {
    Database db;
    db.add(history::install); db.run(history::setup);
    if (mode=="run") db.run(history::compare_all);
    if (mode=="run" || mode=="check") db.run(history::check_all);
    else if (mode=="test") db.show("SELECT checked(history_masks(10915276,14589894,48000).wf=512,'native win mask') AS endpoint");
}

int main(int argc,char** argv) try {
    history::unit_payments(); history::unit_bounds(); history::unit_floats();
    string mode=argc==2 ? argv[1] : "";
    require(mode=="test" || mode=="run" || mode=="check","Specify test, run or check");
    execute(mode);
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
