#pragma once
#include "payouts.hpp"
#include "database.hpp"

// The bridge uses primitive, non-null BIGINTs. SQL guards unknown or nonpositive returns.
using AmountColumn = Sat*;
inline AmountColumn column(duckdb_vector vector) {
    return static_cast<AmountColumn>(duckdb_vector_get_data(vector));
}

inline AmountColumn argument(duckdb_data_chunk chunk, idx_t i) {
    return column(duckdb_data_chunk_get_vector(chunk,i));
}

struct PayoutColumns {
    std::array<AmountColumn,12> field{};
    explicit PayoutColumns(duckdb_vector result) {
        for (size_t i=0;i<field.size();++i)
            field[i]=column(duckdb_struct_vector_get_child(result,i));
    }

    void put(idx_t i, size_t offset, const Gross& g) {
        field[offset][i]=g.floor;
        field[offset+1][i]=g.nearest;
        field[offset+2][i]=g.ceiling;
        field[offset+3][i]=g.tie;
    }

    void compute(idx_t i, Sat stake, Sat published, Sat threshold) {
        put(i,0,payout(stake,published,1000));
        put(i,4,historical_model(stake,threshold));
        put(i,8,payout(stake,1,200));
    }
};

inline void compute_amounts(duckdb_function_info info, duckdb_data_chunk input, duckdb_vector output) try {
    PayoutColumns result(output);
    auto stakes=argument(input,0), published=argument(input,1), thresholds=argument(input,2);
    for(idx_t i=0;i<duckdb_data_chunk_get_size(input);++i)
        result.compute(i,stakes[i],published[i],thresholds[i]);
} catch (const std::exception& e) {
    duckdb_scalar_function_set_error(info,e.what());
}

inline void compute_cases(duckdb_function_info, duckdb_data_chunk input, duckdb_vector output) {
    auto stakes=argument(input,0), paid=argument(input,1), expected=argument(input,2);
    auto lost=argument(input,3), fees=argument(input,4), result=column(output);
    for(idx_t i=0;i<duckdb_data_chunk_get_size(input);++i)
        result[i]=possible_labels(stakes[i],paid[i],expected[i],lost[i],fees[i]);
}

inline duckdb_logical_type amounts_type(duckdb_logical_type number) {
    const char* names[] = {"menu_floor","menu_nearest","menu_ceiling","menu_tie",
        "model_floor","model_nearest","model_ceiling","model_tie","loss_floor","loss_nearest","loss_ceiling","loss_tie"};
    std::array<duckdb_logical_type,12> members;
    members.fill(number);
    return duckdb_create_struct_type(members.data(),names,members.size());
}

struct Native {
    duckdb_scalar_function fn=duckdb_create_scalar_function();
    duckdb_logical_type number=duckdb_create_logical_type(DUCKDB_TYPE_BIGINT);

    Native(const char* name,int arity,duckdb_scalar_function_t evaluate) {
        duckdb_scalar_function_set_name(fn,name);
        for(int arg=0;arg<arity;++arg) duckdb_scalar_function_add_parameter(fn,number);
        duckdb_scalar_function_set_function(fn,evaluate);
    }

    ~Native() {
        duckdb_destroy_scalar_function(&fn);
        duckdb_destroy_logical_type(&number);
    }

    void add(duckdb_connection db,duckdb_logical_type result) {
        duckdb_scalar_function_set_return_type(fn,result);
        require(duckdb_register_scalar_function(db,fn)==DuckDBSuccess,"Cannot register native payout rule");
    }
};

inline void install_rules(duckdb_connection db) {
    Native amounts("amounts_sats",3,compute_amounts),cases("labels_sats",5,compute_cases);
    auto output=amounts_type(amounts.number);
    amounts.add(db,output);
    duckdb_destroy_logical_type(&output);
    cases.add(db,cases.number);
}
