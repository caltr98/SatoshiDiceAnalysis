#include "../../database.hpp"

int main() try {
    Database db;
    db.run("SET threads=1; SET memory_limit='4GiB'; SET temp_directory='history/qa/tmp';");
    db.inspect();
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
