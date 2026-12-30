#include "../../read_ledger.h"
#include <array>
#include <unordered_map>
#include <unordered_set>
#include <cstdint>
#include <limits>
#include <memory>

const string source = "chain-inputs/";
unordered_map<Id,string> games;
array<Id,65536> match_id{};
struct Row { string data, hash; Id id; };
vector<vector<Row>> chunks;
vector<Row*> index_by_id;

void insist(bool ok, const char* message) {
    if (!ok) throw runtime_error(message);
}

void load_targets() {
    ifstream input("../../../btc-service-extension/btc-target-address-ids.tsv");
    string address; Id key;
    while (input >> key >> address) { games.emplace(key,address); match_id.at(key%65536)=key; }
    insist(input.eof() && games.size()==27,"target catalogue");
    insist(count_if(match_id.begin(),match_id.end(),[](Id v){ return v!=0; })==27,"target collision");
}

bool target(Id key) {
    return key>0 && match_id[key%65536]==key;
}

bool contains_target(Text side) {
    while (!side.empty()) {
        auto item=field(side,';');
        if (target(number(item))) return true;
    }
    return false;
}

bool relevant(Text row) {
    field(row,':');
    return contains_target(field(row,':')) || contains_target(row);
}

size_t aligned(ifstream& in, size_t pos) {
    if (!pos) return 0;
    in.seekg(pos-1);
    in.ignore(numeric_limits<streamsize>::max(),'\n');
    return static_cast<size_t>(in.tellg());
}

template<class Visit>
void read_bytes(const string& path, size_t start, size_t stop, Visit visit) {
    ifstream in(path,ios::binary);
    insist(in.good(),"input unavailable");
    string row;
    for (size_t pos=aligned(in,start);pos<stop && getline(in,row);pos+=row.size()+1) visit(row);
    insist(!in.bad(),"read failure");
}

size_t filesize(const string& path) {
    struct stat s;
    insist(!stat(path.c_str(),&s) && s.st_size>0,"source metadata");
    return s.st_size;
}

template<class Visit>
void parallel_read(const string& name, Visit visit) {
    const string path=source+name;
    size_t total=filesize(path), n=chunks.size();
    #pragma omp parallel for schedule(static)
    for (size_t i=0;i<n;++i)
        read_bytes(path,total*i/n,total*(i+1)/n,[&](const string& row){ visit(row,i); });
}

struct Coverage {
    Id lines=0,last=-1,first=-1,tip=-1,largest=-1,irregular=0,later=0;
    void observe(Id id) {
        if (first<0) first=id;
        if (last>=0 && last+1!=id) ++irregular;
        largest=max(largest,id);
        last=id; ++lines; later+=tip>=306728;
    }
};
vector<Coverage> coverage;

void receive(const string& data, size_t i) {
    if (data.empty()) return;
    auto& c=coverage[i]; Text row=data; field(row,',');
    c.tip=number(row); c.observe(number(row));
    if (relevant(row)) chunks[i].push_back({data,"",c.last});
}

void record_range(const Coverage& c, Id& largest, Id& lines,Id& later) {
    cerr<<"range "<<c.first<<' '<<c.last<<" rows "<<c.lines<<" nonconsecutive "<<c.irregular<<endl;
    largest=max(largest,c.largest);
    lines+=c.lines; later+=c.later;
}

void place(Row& row) {
    auto& existing=index_by_id.at(row.id);
    insist(!existing,"repeated address-linked transaction identifier");
    existing=&row;
}

void index_rows() {
    Id largest=-1,lines=0,later=0;
    for (const auto& c:coverage) record_range(c,largest,lines,later);
    cerr<<"ledger rows "<<lines<<" extension "<<later<<" through "<<coverage.back().tip<<endl;
    insist(coverage.back().tip==762260,"unexpected chain tip"); index_by_id.resize(largest+1,nullptr);
    for (auto& part:chunks) for (auto& row:part) place(row);
}

void store_hash(Row& row,Text hash) {
    #pragma omp critical
    {
        insist(row.hash.empty() || hash==row.hash,"conflicting transaction hash");
        row.hash=string(hash);
    }
}

void recover(const string& line,size_t) {
    if (line.empty()) return;
    Text rest=line; auto hash=field(rest,',');
    Id id=number(rest);
    if (auto* ptr=index_by_id.at(id)) store_hash(*ptr,hash);
}

void extract() {
    chunks.resize(omp_get_max_threads()); coverage.resize(chunks.size());
    parallel_read("finalBCUTXO",receive);
    index_rows();
    cerr<<"identifier slots "<<index_by_id.size()<<endl;
    parallel_read("mapTxHash2Ids.csv",recover);
}

struct Coin { Id recipient, value, previous, ordinal; };
struct Tx { Id time,height,fee; vector<Coin> inputs,outputs; Text raw_outputs; };

Coin coin(Text item, bool input) {
    auto owner=number(item), amount=number(item);
    auto previous=input ? number(item) : -1;
    auto ordinal=number(item);
    insist(item.empty(),"malformed coin");
    return {owner,amount,previous,ordinal};
}

void parse_side(Text list, bool input, vector<Coin>& side) {
    while (!list.empty()) side.push_back(coin(field(list,';'),input));
}

void parse_header(Text header, Tx& t, Id id) {
    t.time=number(header); t.height=number(header);
    insist(number(header)==id,"transaction id");
    field(header,',');
    t.fee=number(header);
}

Tx parse(const Row& r) {
    Tx t; Text row=r.data;
    parse_header(field(row,':'),t,r.id);
    parse_side(field(row,':'),true,t.inputs);
    t.raw_outputs=row; parse_side(row,false,t.outputs);
    return t;
}

using Key=uint64_t;
Key key(Id tx, Id vout) {
    insist(tx>=0 && tx<=UINT32_MAX && vout>=0 && vout<=UINT32_MAX,"outpoint domain");
    return (Key(tx)<<32)|Key(vout);
}

struct Spend { Row* row; Id address,value,links; };
unordered_map<Key,Spend> spends;

Id links(const vector<Coin>& coins) {
    return count_if(coins.begin(),coins.end(),[](const Coin& c){return target(c.recipient);});
}

void insert_spend(Row& row,const Coin& in, Id n) {
    Spend s={&row,in.recipient,in.value,n};
    insist(spends.emplace(key(in.previous,in.ordinal),s).second,"multiply spent outpoint");
}

void collect(Row& r) {
    insist(r.hash.size()==64,"missing hash");
    auto t=parse(r); auto n=links(t.inputs);
    for (const auto& in:t.inputs) if (target(in.recipient)) insert_spend(r,in,n);
}

struct Funding { unordered_set<Id> inputs,markers; Id first=-1,marked=0; };
Funding sources(const Tx& t) {
    Funding f;
    if (!t.inputs.empty()) f.first=t.inputs.front().recipient;
    for (const auto& c:t.inputs) f.inputs.insert(c.recipient);
    for (const auto& c:t.outputs) if (!target(c.recipient) && c.value==543210) { f.markers.insert(c.recipient); ++f.marked; }
    return f;
}

struct Amount { Id count=0,sats=0; void add(Id v){ ++count; sats+=v; } };
struct Returns { Amount first,any,custom; };
Returns destinations(const Funding& f,const Tx& t) {
    Returns totals;
    for (const auto& c:t.outputs) {
        if (f.first==c.recipient) totals.first.add(c.value);
        if (f.inputs.count(c.recipient)) totals.any.add(c.value);
        if (f.markers.count(c.recipient)) totals.custom.add(c.value);
    }
    return totals;
}

template<class... Values>
void emit(const Values&... values) {
    ((cout<<'\t'<<values), ...);
}

void response(const Spend& s,const Funding& f) {
    auto t=parse(*s.row);
    auto x=destinations(f,t);
    emit(s.row->hash,s.row->id,t.time,t.height,t.fee,s.links,t.inputs.size(),t.outputs.size());
    emit(x.first.count,x.first.sats,x.any.count,x.any.sats,x.custom.count,x.custom.sats,t.raw_outputs);
}

Id bets=0, matched_spends=0, multiple=0;
void link_output(const Funding& f, const Coin& c, Key k) {
    auto it=spends.find(k);
    if (it==spends.end()) { cout<<string(15,'\t'); return; }
    auto& s=it->second;
    insist(s.value==c.value && s.address==c.recipient,"input reference mismatch");
    response(s,f); ++matched_spends;
}

void deposit(const Row& r,const Tx& t,const Funding& f,Id n,size_t v) {
    const auto& c=t.outputs[v]; cout<<r.hash;
    emit(v,r.id,t.time,t.height,games.at(c.recipient),c.value,n,t.inputs.size(),f.first);
    emit(f.marked,f.markers.size(),f.markers.size()==1 ? *f.markers.begin() : -1);
    link_output(f,c,key(r.id,v));
    cout<<'\n'; ++bets; multiple+=n>1;
}

void trace(const Row& r) {
    auto t=parse(r); Id n=links(t.outputs);
    if (!n) return;
    auto f=sources(t);
    for (size_t v=0;v<t.outputs.size();++v)
        if (target(t.outputs[v].recipient)) deposit(r,t,f,n,v);
}

void write_header() {
    cout<<"bet_txid\tbet_vout\tchain_id_num\tbet_time\tbet_height\taddress\tsent\tn_target\tn_funding\tfirst_id"
          "\tmarker_count\tmarker_ids\tmarker_id\tspend_hash\tspend_id\tspend_time\tspend_height\tspend_fee\ttarget_vins"
          "\tspend_vins\tspend_vouts\tfirst_n\tfirst_sats\tany_n\tany_sats\tmarker_n\tmarker_sats\tspend_outputs\n";
}

void reconcile() {
    for (auto& part:chunks) for (auto& row:part) collect(row);
    cerr<<"identified "<<spends.size()<<" target spends"<<endl;
    write_header();
    for (const auto& part:chunks) for (const auto& row:part) trace(row);
    insist(matched_spends==Id(spends.size()) && cout.flush().good(),"missing payment or output error");
}

int main() try {
    ios::sync_with_stdio(false); load_targets();
    extract();
    reconcile();
    cerr<<"target outputs "<<bets<<" single "<<bets-multiple<<" multiple "<<multiple<<" spent "<<matched_spends<<endl;
    return 0;
} catch(const exception& e) { cerr<<e.what()<<endl; return 1; }
