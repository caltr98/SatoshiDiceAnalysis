#include "match.hpp"
#include <iostream>
#include <fstream>
#include <numeric>
#include <array>
#include <omp.h>
using std::string;

struct Counts {
    I pairs=0, linked=0, multi=0, multiple=0,tied=0,links=0,same=0;
    void record(const Match& m,bool batch) {
        ++pairs; multi+=batch;
        linked+=m.edges>0;
        multiple+=m.multiple; tied+=m.tied;
        links+=m.edges; same+=m.same;
    }
    void merge(const Counts& c) {
        pairs+=c.pairs; linked+=c.linked; multi+=c.multi;
        multiple+=c.multiple; tied+=c.tied; links+=c.links; same+=c.same;
    }
};
struct Scan {
    vector<Bet> bets;
    vector<Trail> path;
    vector<int> cuts;
    vector<char> flags;
    void ranks(const string& file) {
        int maxid=0;
        for(auto& a:bets) maxid=std::max(maxid,a.id);
        vector<std::pair<int,int>> keys(maxid+1);
        loadRanks(file,keys);
        for(auto& a:bets) std::tie(a.left,a.right)=keys[a.id];
    }
    void loadRanks(const string& file,vector<std::pair<int,int>>& keys) {
        std::ifstream in(file); int i,l,r;
        while(in>>i>>l>>r) {
            assert(i>0 && i<int(keys.size()) && !keys[i].first && l>0 && r>0);
            keys[i]={l,r};
        }
        assert(in.eof());
    }
    void append(Bet a) {
        if(bets.empty() || a.actor!=bets.back().actor) cuts.push_back(bets.size());
        else assert(a.seq>bets.back().seq || (a.seq==bets.back().seq && a.index>bets.back().index));
        bets.push_back(a);
    }
    void load(const string& file) {
        std::ifstream in(file); Bet a;
        while(in>>a.actor>>a.seq>>a.id>>a.index>>a.game>>a.b>>a.n>>a.d>>a.y) append(a);
        assert(in.eof() && !bets.empty());
        path.resize(bets.size()); flags.resize(bets.size()); cuts.push_back(bets.size());
    }
    int init(int first,int stop) {
        int end=first;
        while(end<stop && bets[end].seq==bets[first].seq) {path[end]={end}; ++end;}
        verify(first,end); return end;
    }
    void verify(int start,int end) const {
        if(end-start<2 || mode!=Hash) return;
        for(int i=start;i<end;++i) assert(bets[i].left>0 && bets[i].right>0);
    }
    void compare(int i,int j,int end,Rule rule,Counts& counts) {
        if(bets[i].seq+1!=bets[j].seq) return;
        Boundary boundary{bets,path,rule};
        boundary.match(i,j,end);
        flags[j]=boundary.result.multiple+boundary.result.tied;
        counts.record(boundary.result,end-i>2);
    }
    void visit(int i,int stop,Rule rule,Counts& counts) {
        for(int j=init(i,stop);j<stop;) {
            int end=init(j,stop);
            compare(i,j,end,rule,counts);
            i=j; j=end;
        }
    }
    void report(std::ofstream& file,Rule rule) const {
        for(size_t j=0;j<flags.size();++j) if(flags[j])
            file<<rule<<','<<bets[j].actor<<','<<bets[j].seq<<','<<int(flags[j])<<'\n';
    }
    Counts solve(Rule rule) {
        vector<Counts> workers(omp_get_max_threads());
        #pragma omp parallel for schedule(dynamic)
        for(int i=1;i<int(cuts.size());++i) visit(cuts[i-1],cuts[i],rule,workers[omp_get_thread_num()]);
        Counts sum;
        for(auto& c:workers) sum.merge(c);
        return sum;
    }
    void emit(std::ofstream& out,int first,Rule k) const {
        int idx=0;
        for(int i=first;i>=0;i=path[i].next) {
            assert(path[i].first==first);
            out<<k<<','<<bets[first].id<<','<<++idx<<','<<bets[i].id<<'\n';
        }
    }
    void write(std::ofstream& out,Rule rule) const {
        for(int i=0;i<int(path.size());++i)
            if(path[i].first==i && path[i].next>=0) emit(out,i,rule);
    }
};
void run(Scan& scan,Rule k,std::ofstream& out,std::ofstream& audit,std::ofstream& ties) {
    auto c=scan.solve(k);
    scan.write(out,k); scan.report(ties,k);
    audit<<k<<','<<c.pairs<<','<<c.multi<<','<<c.linked<<','<<c.multiple<<','<<c.tied
         <<','<<c.links<<','<<c.same<<'\n';
}
void execute(Scan& scan,const string& prefix) {
    std::ofstream out(prefix+".csv"),audit("results/"+prefix.substr(0,prefix.find('/'))+"-"+prefix.substr(prefix.find('/')+1)+"-matches.csv");
    std::ofstream ties(prefix+"-ties.csv"); ties<<"rule,actor,seq,status\n";
    out<<"rule,whole_key,position,id\n";
    audit<<"rule,pairs,multibet_pairs,linked_pairs,multiple_maximum,tied_after_cost,links,same_address\n";
    for(auto rule:{Flat,M,D}) run(scan,rule,out,audit,ties);
    out.close(); audit.close(); ties.close(); assert(out.good() && audit.good() && ties.good());
}
Mode variant(const string& name) {
    if(name=="reverse") return Reverse;
    if(name=="hash") return Hash;
    if(name=="accuracy") return Accuracy;
    throw std::invalid_argument(name);
}
int main(int argc,char** argv) {
    assert(argc==3); mode=variant(argv[2]); std::ios::sync_with_stdio(false);
    Scan scan;
    scan.load(string(argv[1])+".txt");
    if(mode==Hash) scan.ranks("../"+string(argv[1]).substr(string(argv[1]).find('/')+1)+".ranks");
    execute(scan,argv[1]);
}
