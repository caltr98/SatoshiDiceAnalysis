#include "../../database.hpp"
#include <fstream>

const string home="history/bch/";
const string startup=R"SQL(
SET temp_directory='history/bch/temp';
SET threads=1;
SET memory_limit='1GiB';
SET preserve_insertion_order=false;
CREATE MACRO checked(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
)SQL";

void step(Database& db, const string& name) {
    std::ifstream file(home+name+".sql");
    if (!file) throw std::runtime_error(name);
    std::ostringstream sql;
    sql<<file.rdbuf();
    db.run(sql.str());
}

void examine(Database& db) {
    step(db,"sources");
    db.inspect();
}

constexpr const char* targets[]={
 "1Dice115YcjDrPM9gXFW8iFV9S3j9MtERm","1Dice1FZk6Ls5LKhnGMCLq47tg1DFG763e",
 "1Dice1cF41TGRLoCTbtN33DSdPtTujzUzx","1Dice1wBBY22stCobuE1LJxHX5FNZ7U97N",
 "1Dice2wTatMqebSPsbG4gKgT3HfHznsHWi","1Dice5ycHmxDHUFVkdKGgrwsDDK1mPES3U",
 "1Dice7JNVnvzyaenNyNcACuNnRVjt7jBrC","1Dice7v1M3me7dJGtTX6cqPggwGoRADVQJ",
 "1Dice81SKu2S1nAzRJUbvpr5LiNTzn7MDV","1Dice9GgmweQWxqdiu683E7bHfpb7MUXGd",
 "1DiceoejxZdTrYwu3FMP2Ldew91jq9L2u"
};

void export_address(Database& db, const string& address) {
    std::cerr<<address<<'\n';
    const string sql="COPY (FROM address_rows WHERE address='"+address+"') TO '";
    db.run(sql+home+"temp/"+address+".parquet' (FORMAT PARQUET)");
}

void address_shards(Database& db,bool resume) {
    for(const string address : targets)
        if(!resume || !fs::exists(home+"temp/"+address+".parquet"))
            export_address(db,address);
}

void shards(Database& db,bool resume) {
    step(db,"history");
    db.run("SELECT checked(count(DISTINCT address)=11,'Address count') FROM epochs");
    address_shards(db,resume);
    if(!resume || !fs::exists(home+"temp/mixed.parquet"))
        db.run("COPY (FROM mixed_rows) TO 'history/bch/temp/mixed.parquet' (FORMAT PARQUET)");
}

void merge(Database& db) {
    db.run("COPY (FROM read_parquet(['history/bch/temp/1Dice*.parquet','history/bch/temp/mixed.parquet'])) "
        "TO 'history/bch/bch-outpoints.parquet' (FORMAT PARQUET)");
}

void finish(Database& db, const string& stage) {
    if(stage=="run" || stage=="resume" || stage=="merge") merge(db);
    else if(stage!="reports") throw std::invalid_argument("Unknown stage");
    step(db,"reports");
    step(db,"checks");
}

void execute(Database& db, const string& stage) {
    if(stage=="inspect") return db.inspect();
    if(stage=="prepare") return examine(db);
    step(db,"sources");
    if(stage=="run" || stage=="resume") shards(db,stage=="resume");
    finish(db,stage);
}

int main(int argc,char** argv) try {
    Database db;
    db.run(startup);
    execute(db,argc==2?argv[1]:"");
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
