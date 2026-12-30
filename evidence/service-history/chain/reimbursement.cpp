#include "duckdb.h"
#include <iostream>
#include <stdexcept>
#include <string>

constexpr auto setup=R"SQL(
SET threads=8;
SET memory_limit='4GiB';
SET temp_directory='scratch';
SET max_temp_directory_size='8GiB';
SET TimeZone='UTC';
CREATE VIEW exported AS SELECT * FROM read_parquet('../../../../incoming/bigquery/bch_transactions_478559_845676-*.parquet');
)SQL";

constexpr auto scan=R"SQL(
COPY (
    SELECT hash,block_number,block_timestamp,inputs,outputs,filename
    FROM read_parquet('../../../../incoming/bigquery/bch_transactions_478559_845676-*.parquet',filename=true)
    WHERE hash IN (
     'e15ec8fa6c86a6654405014bf6ee8c8bb806c2b5c5a4a456eef8ffb24a221c9f',
     'f91765e305474d36b62a42c54837b54cbe32a88e9746788b00e213e3b9bfdb55',
     '638741361bf388bad192f47aba4828f99d5fda8dfa340689fc67c2d12c6bec46',
     'ba81d3438891677c6c9ec9c235a780aa6cdfc51f155f4a83ef8d465dcaaaa777')
    ORDER BY block_number,hash
) TO 'reimbursement.parquet' (FORMAT PARQUET)
)SQL";

void print_result(duckdb_result& result) {
    for (idx_t row=0; row<duckdb_row_count(&result); ++row) {
        char* value=duckdb_value_varchar(&result,0,row);
        std::cout<<(value?value:"NULL")<<'\n';
        duckdb_free(value);
    }
}

void run(duckdb_connection db,const char* query) {
    duckdb_result result{};
    if (duckdb_query(db,query,&result)==DuckDBError) throw std::runtime_error(duckdb_result_error(&result));
    print_result(result);
    duckdb_destroy_result(&result);
}

void execute(duckdb_connection db,bool describe) {
    std::cout << duckdb_library_version() << std::endl;
    run(db,setup);
    run(db,describe ? "DESCRIBE exported" : scan);
    if (!describe) run(db,"SELECT hash FROM 'reimbursement.parquet'");
}

int main(int argc,char**) try {
    duckdb_database database{}; duckdb_connection db{};
    if (duckdb_open(nullptr,&database) || duckdb_connect(database,&db)) return 1;
    execute(db,argc>1);
    duckdb_disconnect(&db); duckdb_close(&database);
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
