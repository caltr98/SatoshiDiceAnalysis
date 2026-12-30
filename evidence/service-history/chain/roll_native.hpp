#pragma once
#include "duckdb.h"
#include <openssl/hmac.h>
#include <array>
#include <climits>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>

namespace btc_roll {

// H6 uses the plaintext key and displayed txid. Neither string is hex-decoded.
// Pass -1 for txid alone or a nonnegative output index for txid:decimal_vout.
inline std::string message(std::string_view txid, std::int64_t vout) {
    if (vout < -1) throw std::invalid_argument("Invalid roll output index");
    std::string text(txid);
    if (vout >= 0) text += ":" + std::to_string(vout);
    return text;
}

inline int key_length(std::string_view key) {
    if (key.size() > INT_MAX) throw std::length_error("Roll key too long for OpenSSL");
    return static_cast<int>(key.size());
}

inline std::int64_t number(std::string_view key, const std::string& text) {
    std::array<unsigned char, EVP_MAX_MD_SIZE> digest;
    const auto* data = reinterpret_cast<const unsigned char*>(text.data());
    if (!HMAC(EVP_sha512(), key.data(), key_length(key), data, text.size(), digest.data(), nullptr))
        throw std::runtime_error("HMAC-SHA512 failed");
    return (digest[0] << 8) | digest[1];
}

template<class T>
struct Column {
    T* data;
    std::uint64_t* validity;
    explicit Column(duckdb_vector v)
        : data(static_cast<T*>(duckdb_vector_get_data(v))), validity(duckdb_vector_get_validity(v)) {}
    bool present(idx_t i) const {
        return !validity || duckdb_validity_row_is_valid(validity, i);
    }
};

inline std::string_view bytes(duckdb_string_t& value) {
    return {duckdb_string_t_data(&value), duckdb_string_t_length(value)};
}

struct Inputs {
    Column<duckdb_string_t> keys, hashes;
    Column<std::int64_t> outputs;
    explicit Inputs(duckdb_data_chunk chunk)
        : keys(duckdb_data_chunk_get_vector(chunk, 0)), hashes(duckdb_data_chunk_get_vector(chunk, 1)),
          outputs(duckdb_data_chunk_get_vector(chunk, 2)) {}

    // Missing disclosures can be SQL NULL, empty text or the archive sentinel NULL.
    bool available(idx_t i) const {
        if (!keys.present(i) || !hashes.present(i) || !outputs.present(i)) return false;
        const auto key = bytes(keys.data[i]);
        return !key.empty() && key != "NULL";
    }

    void fill(const Column<std::int64_t>& result, idx_t i) const {
        if (!available(i)) return duckdb_validity_set_row_invalid(result.validity, i);
        const auto text = message(bytes(hashes.data[i]), outputs.data[i]);
        result.data[i] = number(bytes(keys.data[i]), text);
    }
};

inline void evaluate(duckdb_function_info info, duckdb_data_chunk chunk, duckdb_vector output) try {
    duckdb_vector_ensure_validity_writable(output);
    const Inputs in(chunk);
    const Column<std::int64_t> result(output);
    for (idx_t i = 0; i < duckdb_data_chunk_get_size(chunk); ++i) in.fill(result, i);
} catch (const std::exception& e) {
    duckdb_scalar_function_set_error(info, e.what());
}

struct Function {
    duckdb_scalar_function fn = duckdb_create_scalar_function();
    duckdb_logical_type text = duckdb_create_logical_type(DUCKDB_TYPE_VARCHAR);
    duckdb_logical_type integer = duckdb_create_logical_type(DUCKDB_TYPE_BIGINT);
    Function() {
        duckdb_scalar_function_set_name(fn, "roll_native");
        duckdb_scalar_function_add_parameter(fn, text);
        duckdb_scalar_function_add_parameter(fn, text);
        duckdb_scalar_function_add_parameter(fn, integer);
        duckdb_scalar_function_set_return_type(fn, integer);
    }
    ~Function() {
        duckdb_destroy_scalar_function(&fn);
        duckdb_destroy_logical_type(&text);
        duckdb_destroy_logical_type(&integer);
    }
};

} // namespace btc_roll

inline void install_roll(duckdb_connection db) {
    btc_roll::Function roll;
    duckdb_scalar_function_set_special_handling(roll.fn);
    duckdb_scalar_function_set_function(roll.fn, btc_roll::evaluate);
    if (duckdb_register_scalar_function(db, roll.fn) != DuckDBSuccess)
        throw std::runtime_error("Cannot register roll_native");
}
