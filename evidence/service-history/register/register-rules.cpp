#include "../payouts/formula.hpp"
#include <fstream>

void schedule(Database& db, const string& code, const history::Schedule& s) {
    std::ostringstream sql;
    sql << "INSERT INTO rates VALUES ('BTC-" << code << "'," << s.coefficient << ',' << s.constant
        << ',' << s.loss_n << ',' << s.loss_d << ',' << s.fee << ',' << s.minimum << ')';
    db.run(sql.str());
}

void rates(Database& db) {
    db.run("CREATE TABLE rates (code VARCHAR PRIMARY KEY, coeff BIGINT, offset_n BIGINT, "
           "loss_n BIGINT, loss_d BIGINT, fee BIGINT, minimum_return BIGINT)");
    for (size_t i = 0; i < history::rates.size(); ++i)
        schedule(db, std::to_string(i + 1), history::rates[i]);
    db.run("INSERT INTO rates VALUES ('BTC-3a',980,0,1,200,50000,1)");
}

void run_part(Database& db, const string& part) {
    std::ifstream input("history/register/register-rules-" + part + ".sql");
    if (!input) throw std::runtime_error("Missing SQL part " + part);
    std::ostringstream text;
    text << input.rdbuf();
    db.run(text.str());
}

int main() try {
    Database db;
    db.run("SET threads=1; SET memory_limit='256MiB'");
    rates(db);
    for (const string part : {"core", "clocks", "events", "protocol", "checks", "captures", "export"}) run_part(db, part);
    db.show("SELECT chain, component, count(*) AS records FROM published GROUP BY ALL ORDER BY ALL");
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
