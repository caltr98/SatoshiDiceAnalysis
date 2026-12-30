#include <winsqlite/winsqlite3.h>
#include <iostream>
#include <sstream>
#include <stdexcept>

struct SQLite {
    sqlite3* db = nullptr;
    ~SQLite() { sqlite3_close(db); }

    explicit SQLite(const char* path) {
        std::string uri = std::string("file:") + path + "?mode=ro&immutable=1";
        int flags = SQLITE_OPEN_READONLY | SQLITE_OPEN_URI;
        if (sqlite3_open_v2(uri.c_str(), &db, flags, nullptr) != SQLITE_OK)
            throw std::runtime_error(sqlite3_errmsg(db));
    }

    static int print(void*, int n, char** cells, char** names) {
        for (int i=0; i<n; ++i)
            std::cout << (i ? "\t" : "") << names[i] << "=" << (cells[i] ? cells[i] : "NULL");
        std::cout << '\n';
        return 0;
    }

    void inspect() {
        std::ostringstream sql;
        sql << std::cin.rdbuf();
        if (sqlite3_exec(db, sql.str().c_str(), print, nullptr, nullptr) != SQLITE_OK)
            throw std::runtime_error(sqlite3_errmsg(db));
    }
};

int main(int argc, char** argv) try {
    if (argc!=2) throw std::invalid_argument("Provide the original SQLite source file");
    SQLite db(argv[1]);
    db.inspect();
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
