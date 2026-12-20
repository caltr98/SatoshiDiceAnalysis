#pragma once
#include "database.hpp"
#include <vector>
#include <array>
#include <cstdint>
#include <fstream>
#include <algorithm>
#include <cstring>
#include <cassert>
#include <numeric>
using I = int64_t;
using Wide = __int128;
using std::vector;
inline void check(bool ok, const string& msg) {
    if (!ok) throw std::runtime_error(msg);
}
inline string file_text(const string& path) {
    std::ifstream in(path);
    check(in.good(),"Cannot open "+path);
    return string(std::istreambuf_iterator<char>(in),{});
}
inline duckdb_connection native_conn=nullptr;
inline void capture_conn(duckdb_connection c) { native_conn=c; }
struct Chunk {
    duckdb_data_chunk data;
    explicit Chunk(duckdb_data_chunk ptr): data(ptr) {}
    ~Chunk(){ duckdb_destroy_data_chunk(&data); }
    Chunk(const Chunk&)=delete;
    idx_t n() const { return duckdb_data_chunk_get_size(data); }
    template<class T> const T* col(idx_t j) const {
        auto vec=duckdb_data_chunk_get_vector(data,j);
        return static_cast<const T*>(duckdb_vector_get_data(vec));
    }
};
struct Engine {
    Database db;
    Engine(){
        db.run(file_text("src/config.sql"));
        db.add(capture_conn);
    }
    void run(const string& s){db.run(s);}
    template<class Callback> void rows(const string& s,Callback visit){
        Result r;
        auto rc=duckdb_query(native_conn,s.c_str(),&r.result);
        if(rc==DuckDBError) throw std::runtime_error(duckdb_result_error(&r.result));
        each(r.result,visit);
    }
    template<class Callback> void each(duckdb_result& r,Callback visit){
        const auto count=duckdb_result_chunk_count(r);
        for(idx_t j=0;j<count;++j) visit(Chunk(duckdb_result_get_chunk(r,j)));
    }
};
struct Writer {
    duckdb_appender app=nullptr;
    explicit Writer(const string& table){
        check(duckdb_appender_create(native_conn,nullptr,table.c_str(),&app)==DuckDBSuccess,"create "+table);
    }
    ~Writer(){ if(app)duckdb_appender_destroy(&app); }
    void finish(){ check(duckdb_appender_destroy(&app)==DuckDBSuccess,"appender close"); }
    void add(I x){ check(duckdb_append_int64(app,x)==DuckDBSuccess,"append int"); }
    void real(double x){ check(duckdb_append_double(app,x)==DuckDBSuccess,"append double"); }
    void end(){ check(duckdb_appender_end_row(app)==DuckDBSuccess,"row append"); }
    template<class... T> void line(T... values){ (add(values),...);end(); }
};
template<class T> int guarded(T work) {
    try { work(); return 0; }
    catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
}
