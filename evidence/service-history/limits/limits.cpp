#include "../../database.hpp"
#include "sources.hpp"
#include "returns.hpp"
#include "exports.hpp"

void setup(Database& db) {
    db.run("SET threads=8; SET memory_limit='4GiB'; SET temp_directory='history/limits/temp'");
    db.run(limit_sources);
    db.run(catalog);
    db.run(limit_documents);
}

void census(Database& db) {
    db.run(limit_returns);
    db.run(limit_checks);
    db.run(limit_aggregate);
    db.run(limit_exports);
    db.show(limit_verification);
}

void execute(const string& command) {
    Database db;
    setup(db);
    if (command=="inspect") return db.inspect();
    if (command=="census") return census(db);
    throw std::invalid_argument("Expected inspect or census");
}

int main(int argc, char** argv) try {
    execute(argc==2 ? argv[1] : "");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
