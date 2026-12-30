#include "hmac.hpp"
#include "derive.hpp"
#include "verify.hpp"

constexpr char config[] = R"SQL(
SET threads=8;
SET memory_limit='4GiB';
SET temp_directory='history/protocol/temp';
)SQL";

void rebuild(Database& db) {
    if (fs::exists("history/protocol/rolls.parquet")) throw std::runtime_error("Roll file already exists");
    db.run(preflight);
    std::cout << "Recomputing BTC rolls" << std::endl;
    db.run(save);
}

void execute(Database& db, const string& mode) {
    db.add(install);
    db.run(string(source) + derive);
    if (mode == "inspect") return db.inspect();
    if (mode == "build") rebuild(db);
    if (mode == "build" || mode == "verify") verify(db);
}

int main(int argc, char** argv) try {
    Database db;
    db.run(config);
    if (argc != 2) throw std::runtime_error("Expected build, verify or inspect");
    execute(db, argv[1]);
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
