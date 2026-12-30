#include "server.hpp"
#include <algorithm>
#include <charconv>
#include <filesystem>
#include <limits>
#include <omp.h>
#include <unordered_set>
#include <vector>

namespace {
using Id=long long;
using Ids=std::unordered_set<Id>;
using Matches=std::vector<std::pair<Id,string>>;
const string input="chain-inputs/mapAddr2Ids.csv";
const string path="history/chain/recipient-";

Ids wanted() {
    std::ifstream ids(path+"ids.txt");
    Ids values; Id id;
    while (ids>>id) values.insert(id);
    if (!ids.eof() || values.empty()) throw std::runtime_error("ID list");
    return values;
}

void seek_line(std::ifstream& in,size_t offset) {
    if (offset==0) return;
    in.seekg(offset-1);
    in.ignore(std::numeric_limits<std::streamsize>::max(),'\n');
}

void inspect(const string& s,const Ids& ids,Matches& dest) {
    auto split=s.rfind(','); Id value=-1;
    if (split==string::npos) throw std::runtime_error("missing address delimiter");
    auto parsed=std::from_chars(s.data()+split+1,s.data()+s.size(),value);
    if (parsed.ec!=std::errc() || parsed.ptr!=s.data()+s.size()) throw std::runtime_error("map row");
    if (ids.count(value)) dest.emplace_back(value,s.substr(0,split));
}

void scan(size_t begin,size_t end,const Ids& ids,Matches& dest) {
    std::ifstream in(input,std::ios::binary); string row;
    if (!in) throw std::runtime_error("address map input");
    seek_line(in,begin);
    for (size_t pos=in.tellg();pos<end && std::getline(in,row);pos+=row.size()+1) inspect(row,ids,dest);
    if (in.bad()) throw std::runtime_error("address map read");
}

void part(size_t index,const Ids& ids,std::vector<Matches>& dest,std::vector<string>& errors) try {
    size_t n=std::filesystem::file_size(input),k=dest.size();
    scan(index*n/k,(index+1)*n/k,ids,dest[index]);
} catch(const std::exception& e){ errors.at(index)=e.what(); }

void save(const std::vector<Matches>& parts) {
    std::ofstream out(path+"map.tsv");
    out<<"id\tlabel\n";
    for (auto& matches:parts) for (auto& p:matches) out<<p.first<<'\t'<<p.second<<'\n';
    if (!out.flush()) throw std::runtime_error("address output");
}

void lookup(const Ids& keys) {
    std::vector<Matches> result(omp_get_max_threads()); std::vector<string> errors(result.size());
    #pragma omp parallel for schedule(static)
    for (size_t i=0;i<result.size();++i) part(i,keys,result,errors);
    for (auto& e:errors) if (!e.empty()) throw std::runtime_error(e);
    save(result);
}
}

int main(int argc,char** argv) try {
    Work w; w.step("recipient-keys");
    if (argc==2 && string(argv[1])=="scan") lookup(wanted());
    w.step("recipient-analysis");
    w.show("FROM 'history/qa/btc-recipient-totals.csv'");
    return 0;
} catch(const std::exception& e) {std::cerr<<e.what()<<'\n'; return 1;}
