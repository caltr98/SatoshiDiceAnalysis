#pragma once
#include "cash-address.hpp"
#include "duckdb.h"

namespace cash_sql {
struct Function {
    duckdb_scalar_function fn=duckdb_create_scalar_function();
    duckdb_logical_type text=duckdb_create_logical_type(DUCKDB_TYPE_VARCHAR);
    ~Function() {duckdb_destroy_scalar_function(&fn); duckdb_destroy_logical_type(&text);}
};

inline void put(duckdb_vector out,idx_t i,duckdb_string_t& raw) {
    std::string source(duckdb_string_t_data(&raw),duckdb_string_t_length(raw));
    auto dest=bch_address::canonical(source);
    if (!dest.empty()) duckdb_vector_assign_string_element_len(out,i,dest.data(),dest.size());
    else duckdb_validity_set_row_invalid(duckdb_vector_get_validity(out),i);
}

inline void convert(duckdb_function_info info,duckdb_data_chunk chunk,duckdb_vector out) try {
    auto input=duckdb_data_chunk_get_vector(chunk,0);
    auto raw=static_cast<duckdb_string_t*>(duckdb_vector_get_data(input));
    auto valid=duckdb_vector_get_validity(input); duckdb_vector_ensure_validity_writable(out);
    for(idx_t i=0;i<duckdb_data_chunk_get_size(chunk);++i)
        if (!valid || duckdb_validity_row_is_valid(valid,i)) put(out,i,raw[i]);
} catch(const std::exception& e){ duckdb_scalar_function_set_error(info,e.what()); }

inline void specify(Function& f) {
    duckdb_scalar_function_set_name(f.fn,"cash_address");
    duckdb_scalar_function_add_parameter(f.fn,f.text);
    duckdb_scalar_function_set_return_type(f.fn,f.text);
    duckdb_scalar_function_set_function(f.fn,convert);
}

inline void install(duckdb_connection db) {
    Function f; specify(f);
    if (duckdb_register_scalar_function(db,f.fn)!=DuckDBSuccess)
        throw std::runtime_error("cash_address registration");
}
}
