#pragma once
#define NOMINMAX
#include "../../database.hpp"
#include <windows.h>
#include <bcrypt.h>
#include <array>

struct Bytes {
    PUCHAR data;
    ULONG size;
    explicit Bytes(duckdb_string_t& x)
        : data(reinterpret_cast<PUCHAR>(const_cast<char*>(duckdb_string_t_data(&x)))),
          size(duckdb_string_t_length(x)) {}
};

inline uint16_t number(Bytes key, Bytes message) {
    std::array<UCHAR, 64> digest{};
    const auto status = BCryptHash(BCRYPT_HMAC_SHA512_ALG_HANDLE, key.data, key.size,
                                   message.data, message.size, digest.data(), static_cast<ULONG>(digest.size()));
    if (status < 0) throw std::runtime_error("BCrypt HMAC-SHA512 failure " + std::to_string(status));
    return static_cast<uint16_t>((digest[0] << 8) | digest[1]);
}

inline duckdb_string_t* strings(duckdb_data_chunk chunk, idx_t column) {
    auto input = duckdb_data_chunk_get_vector(chunk, column);
    return static_cast<duckdb_string_t*>(duckdb_vector_get_data(input));
}

// SQL passes empty text for a missing secret. Leave the corresponding roll null.
inline void fill(duckdb_data_chunk chunk, duckdb_vector output, idx_t i) {
    Bytes key(strings(chunk, 0)[i]);
    if (key.size == 0) return duckdb_validity_set_row_invalid(duckdb_vector_get_validity(output), i);
    auto result = static_cast<uint16_t*>(duckdb_vector_get_data(output));
    result[i] = number(key, Bytes(strings(chunk, 1)[i]));
}

inline void evaluate(duckdb_function_info info, duckdb_data_chunk chunk, duckdb_vector output) try {
    duckdb_vector_ensure_validity_writable(output);
    for (idx_t i = 0; i < duckdb_data_chunk_get_size(chunk); ++i) fill(chunk, output, i);
} catch (const std::exception& e) {
    duckdb_scalar_function_set_error(info, e.what());
}

struct RollFunction {
    duckdb_scalar_function fn = duckdb_create_scalar_function();
    duckdb_logical_type text = duckdb_create_logical_type(DUCKDB_TYPE_VARCHAR);
    duckdb_logical_type roll = duckdb_create_logical_type(DUCKDB_TYPE_USMALLINT);

    RollFunction() {
        duckdb_scalar_function_set_name(fn, "classic_roll");
        duckdb_scalar_function_add_parameter(fn, text);
        duckdb_scalar_function_add_parameter(fn, text);
        duckdb_scalar_function_set_function(fn, evaluate);
        duckdb_scalar_function_set_return_type(fn, roll);
    }
    ~RollFunction() {
        duckdb_destroy_scalar_function(&fn);
        duckdb_destroy_logical_type(&text);
        duckdb_destroy_logical_type(&roll);
    }
};

inline void install(duckdb_connection db) {
    RollFunction roll;
    duckdb_scalar_function_set_special_handling(roll.fn);
    if (duckdb_register_scalar_function(db, roll.fn) != DuckDBSuccess)
        throw std::runtime_error("Could not register classic_roll");
}
