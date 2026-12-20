// Classify a raise only if every admissible order of these steps that fits
// the same progression agrees. Ignoring external boundaries is conservative.
#include "scan.hpp"
#include <iostream>
#include <set>
#include <tuple>

namespace {
using Mask = unsigned long long;
struct Step { I h,b,y,n,d; };
struct Run {
    int key;
    vector<Step> v;
    vector<std::pair<int,int>> edges;
    bool reference=false;
    int status=0;
};
struct State {
    Mask left;
    int prior=-1, first=-1, level=1;
    bool up=false;
};

bool rose(const Step& a,const Step& b) { return !a.y && b.b>a.b; }
int nextLevel(int level,const Step& a) { return a.y ? std::max(1,level-1) : level+1; }

Target target(Rule rule,const Step& base,const Step& a,const Step& b,int level) {
    if(rule==M && a.y) return {base.b,1};
    Wide divisor=b.n-b.d;
    if(rule==M) return {Wide(a.b)*a.n*b.d,Wide(a.d)*divisor};
    return {Wide(level)*base.b*(base.n-base.d)*b.d,Wide(base.d)*divisor};
}

void append(vector<Run>& all,int key,int position,const Step& s) {
    if(all.empty() || all.back().key!=key) all.push_back({key});
    auto& r=all.back();
    check(int(r.v.size())+1==position && s.b>0 && s.n>s.d && s.d>0 && (s.y==0||s.y==1),"step");
    if(position>1) r.reference|=rose(r.v.back(),s);
    r.v.push_back(s);
}
void addEdge(vector<Run>& all,size_t& pos,int key,int a,int b) {
    while(pos<all.size() && all[pos].key<key) ++pos;
    check(pos<all.size() && all[pos].key==key && a>=1 && a<b && b<=int(all[pos].v.size()),"edge order");
    all[pos].edges.emplace_back(a-1,b-1);
}
vector<Run> load(const string& prefix) {
    vector<Run> runs; int k,i,j; Step s; size_t p=0;
    std::ifstream a(prefix+".steps"),b(prefix+".edges");
    while(a>>k>>i>>s.h>>s.b>>s.y>>s.n>>s.d) append(runs,k,i,s);
    while(b>>k>>i>>j) addEdge(runs,p,k,i,j);
    check(a.eof()&&b.eof()&&!runs.empty(),"input"); return runs;
}

void validate(const Run& r,Rule rule) {
    int level=1;
    for(size_t j=1;j<r.v.size();++j) {
        const auto& a=r.v[j-1]; const auto& b=r.v[j];
        level=nextLevel(level,a);
        check(a.h<=b.h && within(b.b,target(rule,r.v.front(),a,b,level),5),"invalid candidate");
    }
}
bool fixedValue(const Run& r) {
    auto same=[&](const Step& a){return a.b==r.v.front().b;};
    if(std::all_of(r.v.begin(),r.v.end(),same)) return true;
    if(std::all_of(r.v.begin(),r.v.end(),[](const Step& a){return a.y;})) return true;
    return std::adjacent_find(r.v.begin(),r.v.end(),[](const Step& a,const Step& b){return a.h==b.h;})==r.v.end();
}
bool lowerOdds(const Step& a,const Step& b) { return Wide(a.n)*b.d<Wide(b.n)*a.d; }
bool forcedMartingale(const Run& r,const Step& high) {
    int losses=0;
    for(auto& a:r.v) if(!a.y) {
        if(95*Wide(a.n)*high.d<=100*Wide(high.n-high.d)*a.d) return false;
        ++losses;
    }
    return losses>1 || (losses==1 && r.v.back().y && r.v.back().h>r.v.front().h &&
        std::none_of(r.v.begin(),r.v.end(),[&](const Step& a){return !a.y && a.h==r.v.back().h;}));
}
// With no non-terminal loss, normalized stakes b*(m-1) lie in [0.95,1.05]
// times the opening unit. The first loss followed by another step raises the
// normalized stake to at least 1.90 units. The same set cannot satisfy both.
// For sufficiently close multipliers this also implies an actual stake raise.
bool fixedByOdds(const Run& r,Rule rule) {
    auto [lo,hi]=std::minmax_element(r.v.begin(),r.v.end(),lowerOdds);
    if(rule==M) return forcedMartingale(r,*hi);
    return 190*Wide(lo->n-lo->d)*hi->d>105*Wide(hi->n-hi->d)*lo->d;
}

struct Search {
    const Run& r;
    Rule rule;
    vector<Mask> need;
    std::set<std::tuple<Mask,int,int,int,bool>> visited;
    bool limited=false;
    Search(const Run& source,Rule k):r(source),rule(k),need(r.v.size()) {
        for(auto [i,j]:r.edges) need[j]|=1ULL<<i;
    }
    bool visit(State s) {
        if(!s.left) return s.up!=r.reference;
        if(visited.size()>=1000000) {limited=true;return true;}
        if(!visited.emplace(s.left,s.prior,s.first,s.level,s.up).second) return false;
        return choose(s);
    }
    bool choose(State s) {
        I h=r.v[__builtin_ctzll(s.left)].h;
        for(Mask m=s.left;m && r.v[__builtin_ctzll(m)].h==h;m&=m-1)
            if(take(s,__builtin_ctzll(m))) return true;
        return false;
    }
    bool extend(State& s,int j) {
        const auto& a=r.v[s.prior]; const auto& b=r.v[j];
        s.up|=rose(a,b);
        if(s.up && r.reference) return false;
        if(rule==D) s.level=nextLevel(s.level,a);
        return within(b.b,target(rule,r.v[s.first],a,b,s.level),5);
    }
    bool take(State s,int j) {
        if(need[j]&s.left) return false;
        if(s.prior>=0 && !extend(s,j)) return false;
        if(s.prior<0) s.first=j;
        s.prior=j; s.left^=1ULL<<j;
        return visit(s);
    }
};
int search(const Run& r,Rule rule) {
    if(r.v.size()>63) return 5;
    Search s(r,rule);
    bool possible=s.visit({(1ULL<<r.v.size())-1});
    return s.limited ? 5 : possible ? 4 : 3;
}
int certify(const Run& r,Rule rule) {
    validate(r,rule);
    if(fixedValue(r)) return 1;
    if(fixedByOdds(r,rule)) return 2;
    return search(r,rule);
}
void solve(vector<Run>& all,Rule rule) {
    #pragma omp parallel for schedule(dynamic)
    for(int i=0;i<int(all.size());++i) all[i].status=certify(all[i],rule);
}
void save(const vector<Run>& all,const string& prefix) {
    std::ofstream out(prefix+".csv");
    out<<"whole_key,reference_raise,test\n";
    for(auto& r:all) out<<r.key<<','<<r.reference<<','<<r.status<<'\n';
    out.close();check(out.good(),"raise output");
}
}
int main(int argc,char** argv) {
    check(argc==3 && (string(argv[2])=="2" || string(argv[2])=="3"),"check PREFIX 2|3");
    std::ios::sync_with_stdio(false);
    auto all=load(argv[1]);
    solve(all,string(argv[2])=="2" ? M : D);
    save(all,argv[1]);
}
