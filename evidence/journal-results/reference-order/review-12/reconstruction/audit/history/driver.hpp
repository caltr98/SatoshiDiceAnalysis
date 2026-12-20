#pragma once
#include "../database.hpp"
#include <fstream>

class History {
    string path;
    Database db;

    string load(const string& name) {
        std::ifstream input(path+name+".sql");
        if (!input) throw std::runtime_error("Missing statement file "+name);
        std::ostringstream s; s<<input.rdbuf();
        return s.str();
    }
public:
    explicit History(const string& folder) : path("history/"+folder+"/") {
        // Use the same one-thread working set as the BCH merge within the H9 ceiling.
        db.run("SET threads=1; SET memory_limit='1GiB'; SET preserve_insertion_order=false");
        db.run("SET temp_directory='"+path+"tmp'; SET max_temp_directory_size='20GiB'");
        db.run("CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END;");
    }
    void install(void(*fn)(duckdb_connection)) { db.add(fn); }
    void step(const string& name) {
        auto start=std::chrono::steady_clock::now();
        std::cerr<<path<<name<<" ... "<<std::flush;
        db.run(load(name));
        auto elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-start);
        std::cerr<<elapsed.count()<<" s\n";
    }
    void show(const string& query) { db.show(query); }
};
