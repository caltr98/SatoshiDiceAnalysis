#pragma once
#include "duckdb.h"
#include <iostream>
#include <string>
#include <stdexcept>
#include <chrono>
#include <filesystem>
#include <sstream>
#include <iomanip>

namespace fs = std::filesystem;
using std::string;

struct Result {
    duckdb_result result{};
    ~Result() { duckdb_destroy_result(&result); }
    Result(const Result&) = delete;
    Result() = default;

    string cell(idx_t col, idx_t row) {
        char* value = duckdb_value_varchar(&result, col, row);
        string text = value ? value : "NULL";
        duckdb_free(value);
        return text;
    }

    void print_row(idx_t row) {
        for (idx_t col = 0; col < duckdb_column_count(&result); ++col)
            std::cout << (col ? "\t" : "") << cell(col,row);
        std::cout << '\n';
    }

    void print() {
        for (idx_t col = 0; col < duckdb_column_count(&result); ++col)
            std::cout << (col ? "\t" : "") << duckdb_column_name(&result, col);
        std::cout << '\n';
        for (idx_t row = 0; row < duckdb_row_count(&result); ++row) print_row(row);
    }
};

inline constexpr char settings[] = R"SQL(
SET threads = 4;
SET memory_limit = '8GiB';
SET temp_directory = './spill/tmp';
SET max_temp_directory_size = '20GiB';
SET TimeZone = 'UTC';
SET enable_progress_bar = false;
)SQL";

class Database {
    duckdb_database database = nullptr;
    duckdb_connection connection = nullptr;

    void query(const string& sql, Result& rows) {
        if (duckdb_query(connection, sql.c_str(), &rows.result) == DuckDBError)
            throw std::runtime_error(duckdb_result_error(&rows.result));
    }

public:
    Database() {
        fs::create_directories("spill");
        if (duckdb_open(nullptr, &database) != DuckDBSuccess) throw std::runtime_error("opening DuckDB");
        if (duckdb_connect(database, &connection) != DuckDBSuccess) throw std::runtime_error("connecting to DuckDB");
        run(settings);
    }
    Database(const Database&) = delete;
    void add(void(*install)(duckdb_connection)) {
        install(connection);
    }
    ~Database() {
        duckdb_disconnect(&connection);
        duckdb_close(&database);
    }

    void run(const string& sql) {
        Result rows;
        query(sql, rows);
    }

    void show(const string& sql) {
        Result rows;
        query(sql, rows);
        rows.print();
    }

    void inspect() {
        std::ostringstream input;
        input << std::cin.rdbuf();
        show(input.str());
    }
};
