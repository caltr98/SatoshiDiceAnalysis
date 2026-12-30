#include "../../database.hpp"
#include <fstream>
#include <set>
#include <regex>

namespace {
const string directory="history/chain/";
const fs::path ledger="../bch-refresh-980113";
using Shards=std::set<string>;

string read_sql(const string& name) {
    std::ifstream in(directory+"multi-local-"+name+".sql");
    if (!in) throw std::runtime_error("missing SQL "+name);
    std::ostringstream data; data<<in.rdbuf();
    return data.str();
}

void discover(const string& folder,Shards& files) {
    const std::regex pattern("transactions_[0-9]+_[0-9]+\\.parquet");
    for (auto& f:fs::directory_iterator(ledger/folder))
        if (std::regex_match(f.path().filename().string(),pattern)) files.insert(f.path().generic_string());
}

Shards sources() {
    Shards files;
    discover("history",files); discover("tail",files);
    if (files.size()!=135) throw std::runtime_error("unexpected cash transaction source count");
    return files;
}

const string state=directory+"tmp/late/";

string identity(const fs::path& name) {
    auto time=fs::last_write_time(name).time_since_epoch().count();
    return std::to_string(fs::file_size(name))+" "+std::to_string(time);
}

bool complete(const string& base,const string& name) {
    if (!fs::exists(base+".ok")) return false;
    std::ifstream in(base+".ok"); string key; std::getline(in,key);
    if (key!=identity(name)) throw std::runtime_error("changed input "+name);
    return true;
}

void save(Database& db,const string& base,const string& name) {
    for (string t:{"spends","payouts","checked_files"})
        db.run("COPY "+t+" TO '"+base+"."+t+".parquet' (FORMAT PARQUET,COMPRESSION ZSTD)");
    std::ofstream out(base+".part"); out<<identity(name)<<'\n'; out.close();
    if (!out) throw std::runtime_error("checkpoint "+name);
    fs::rename(base+".part",base+".ok");
}

void process(Database& db,const string& name,const string& sql) {
    const string base=state+fs::path(name).stem().string();
    if (complete(base,name)) return;
    std::cerr<<name<<std::endl;
    db.run("SET VARIABLE shard='"+name+"';"+sql);
    save(db,base,name);
}

void scan(Database& db) {
    const auto sql=read_sql("initialize")+read_sql("shard");
    fs::create_directories(state);
    for (const auto& file:sources()) process(db,file,sql);
    db.run(read_sql("save"));
}
}

int main(int argc,char** argv) try {
    Database db;
    db.run(read_sql("settings"));
    if (argc==2 && string(argv[1])=="scan") scan(db);
    db.run(read_sql("check"));
    db.show("FROM 'history/qa/bch-late-audit.csv'");
} catch(const std::exception& e){ std::cerr<<e.what()<<'\n'; return 1; }
