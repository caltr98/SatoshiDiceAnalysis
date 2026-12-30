#include "../../database.hpp"
#include <fstream>

void run_part(Database& db, const string& name) {
    std::ifstream file("history/qa/archive-" + name + ".sql");
    if (!file) throw std::runtime_error(name);
    std::ostringstream query;
    query << file.rdbuf();
    db.run(query.str());
}

int main(int argc,char** argv) try {
    Database db;
    db.run("SET threads=1; SET memory_limit='1GiB'; SET temp_directory='history/qa/archive-temp'");
    run_part(db,"sources");
    if (argc==1) db.inspect();
    for (int i=1;i<argc;++i) run_part(db,argv[i]);
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
