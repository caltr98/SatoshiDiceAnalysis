#include "../../database.hpp"
#include <fstream>

void apply_sql(Database& db, const string& part) {
    std::ifstream input("history/register/bch-" + part + ".sql");
    if (!input) throw std::runtime_error(part);
    std::ostringstream sql;
    sql << input.rdbuf();
    db.run(sql.str());
}

int main() try {
    Database db;
    db.run("SET threads=1; SET memory_limit='256MiB'; SET temp_directory='history/register/bch-temp'");
    for (const string part : {"regimes", "limits", "events", "export"}) apply_sql(db, part);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
