#pragma once
#include "../../database.hpp"
#include <fstream>

class Work {
    Database connection;
    string contents(const string& filename) {
        std::ifstream input("history/chain/"+filename+".sql");
        if (!input) throw std::runtime_error("SQL input "+filename);
        std::ostringstream s; s<<input.rdbuf();
        return s.str();
    }
public:
    Work() {
        connection.run("SET threads=8; SET memory_limit='64GiB'; SET preserve_insertion_order=false");
        connection.run("SET temp_directory='scratch'; SET max_temp_directory_size='20GiB'");
        connection.run("CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END;");
        connection.run("SELECT checked(version()='v1.5.5','DuckDB version')");
    }
    void install(void(*fn)(duckdb_connection)) { connection.add(fn); }
    void step(const string& name) {
        auto start=std::chrono::steady_clock::now();
        std::cerr<<name<<" ... "<<std::flush;
        connection.run(contents(name));
        auto elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-start);
        std::cerr<<elapsed.count()<<" s\n";
    }
    void show(const string& sql) { connection.show(sql); }
};
