#include "variable.hpp"

using Fields = std::array<const I*,8>;
static Bet read_step(const Fields& f,idx_t i) {
    return {f[0][i],f[1][i],f[2][i],f[3][i],f[4][i],f[5][i],1,f[6][i],f[7][i]};
}
static void load(Rows& rows,const Chunk& chunk) {
    Fields fields;
    for(idx_t j=0;j<fields.size();j++) fields[j]=chunk.col<I>(j);
    for(idx_t i=0;i<chunk.n();i++) rows.push_back(read_step(fields,i));
}
static Rows read_rows(Engine& db,const string& name) {
    Rows rows;
    auto sql=file_text("steps.sql");
    sql.replace(sql.find("@INPUT@"),7,name);
    db.rows(sql,[&](const Chunk& c){load(rows,c);});
    return rows;
}

static void emit(Writer& sink,const Rows& rows,const Members& out,Rule rule,bool side) {
    for(auto& step:rows) {
        auto& member=out[step.id];
        if(member.opening) sink.line(side,rule,member.opening,step.id,member.step+1,member.size);
    }
}
static void detect(Writer& sink,const Rows& rows,const vector<I>& cuts,Rule rule) {
    auto largest=std::max_element(rows.begin(),rows.end(),[](auto& a,auto& b){return a.id<b.id;});
    Members out(largest->id+1);
    scan(rows,out,cuts,rule,5);
    emit(sink,rows,out,rule,false);
}
// All three rules use the same history. A nonzero game identifies an address series.
static void scan_history(Engine& db,const string& chain,bool address) {
    auto rows=read_rows(db,chain+"-input");
    auto cuts=boundaries(rows,address);
    Writer sink("runs");
    for(Rule rule:{Flat,M,D}) detect(sink,rows,cuts,rule);
    sink.finish();
}
static void single(const string& chain,const string& mode) {
    check((chain=="BTC" || chain=="BCH") && (mode=="player" || mode=="address"),"bad scope");
    Engine db;
    db.run("create table runs(side boolean,rule int,whole_key int,token int,idx int,length int)");
    scan_history(db,chain,mode=="address");
    db.run("copy runs to '"+chain+"-raw.parquet' (compression zstd)");
}
int main(int argc,char** argv){
    return guarded([&]{
        check(argc==3,"chain and mode required");
        single(argv[1],argv[2]);
    });
}
