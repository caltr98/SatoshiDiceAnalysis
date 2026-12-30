#include "database.hpp"
#include "inputs.hpp"
#include "summaries.hpp"

void run_stage(Database& db, const string& command) {
    if (command == "inspect") return db.inspect();
    if (command == "stage") return stage(db);
    if (command == "classify") return create_results(db);
    if (command == "reports") return reports(db);
    throw std::invalid_argument("Unknown stage");
}

void execute(const string& command) {
    Database db;
    db.add(install_rules);
    db.run(sources);
    run_stage(db, command);
}

int main(int argc, char** argv) try {
    execute(argc > 1 ? argv[1] : "");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
