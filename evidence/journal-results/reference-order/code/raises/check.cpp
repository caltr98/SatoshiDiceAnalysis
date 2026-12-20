// Test all orders of the same step set. Dropping external boundary constraints
// enlarges the possibilities, so only a unique answer certifies a label.
#include "scan.hpp"
#include <iostream>
#include <set>
#include <tuple>
#include <omp.h>
using Mask=unsigned long long;
struct Step { I h,b,y,n,d; };
struct Run {
    int key;
    vector<Step> v;
    vector<std::pair<int,int>> edges;
    bool reference=false;
    int status=0;
};
bool rose(Step a,Step b){ return !a.y && b.b>a.b; }
bool joins(Step a,Step b,I base){
    if(a.y) return within(b.b,{base,1},5);
    return within(b.b,{Wide(a.b)*a.n,a.n-a.d},5);
}
void append(vector<Run>& all,int key,int position,Step s){
    if(all.empty() || all.back().key!=key) all.push_back({key});
    auto &r=all.back();
    check(int(r.v.size())+1==position,"step order");
    if(position>1) r.reference|=rose(r.v.back(),s);
    r.v.push_back(s);
}
void addEdge(vector<Run>& all,size_t& pos,int key,int a,int b){
    while(pos<all.size() && all[pos].key<key) ++pos;
    check(pos<all.size() && all[pos].key==key && a>=1 && a<b && b<=int(all[pos].v.size()),"edge order");
    all[pos].edges.emplace_back(a-1,b-1);
}
vector<Run> load(const string& chain){
    vector<Run> runs; int k,i,j; Step s; size_t p=0;
    std::ifstream a(chain+".steps"),b(chain+".edges");
    while(a>>k>>i>>s.h>>s.b>>s.y>>s.n>>s.d) append(runs,k,i,s);
    while(b>>k>>i>>j) addEdge(runs,p,k,i,j);
    check(a.eof()&&b.eof()&&!runs.empty(),"input"); return runs;
}
bool fixedValue(const Run& r){
    I lo=r.v.front().b,hi=lo; bool loss=false,distinct=true; I h=-1;
    for(auto s:r.v){lo=std::min(lo,s.b);hi=std::max(hi,s.b);loss|=!s.y;distinct&=s.h!=h;h=s.h;}
    return !loss || lo==hi || distinct;
}
// At these multipliers a legal post-loss join cannot repeat or lower stake.
bool forcedRaise(const Run& r){
    auto a=r.v.front();
    if(95*a.n<=100*(a.n-a.d)) return false;
    int losses=0;
    for(auto s:r.v) if(!s.y && (++losses>1 || s.h<r.v.back().h)) return true;
    return false;
}
struct Search{
    const Run& r;
    vector<Mask> need;
    std::set<std::tuple<Mask,int,I,bool>> visited;
    bool limited=false;
    explicit Search(const Run& source):r(source),need(r.v.size()){
        for(auto [i,j]:r.edges) need[j]|=1ULL<<i;
    }
    bool visit(Mask left,int prior,I base,bool up){
        if(!left) return up!=r.reference;
        if(visited.size()>=1000000){limited=true;return true;}
        if(!visited.emplace(left,prior,base,up).second) return false;
        return choose(left,prior,base,up);
    }
    bool choose(Mask left,int prior,I base,bool up){
        I h=r.v[__builtin_ctzll(left)].h;
        for(Mask m=left;m && r.v[__builtin_ctzll(m)].h==h;m&=m-1)
            if(take(left,prior,base,up,__builtin_ctzll(m))) return true;
        return false;
    }
    bool take(Mask left,int prior,I base,bool up,int j){
        if(need[j]&left) return false;
        if(prior>=0 && !joins(r.v[prior],r.v[j],base)) return false;
        bool raised=up || (prior>=0 && rose(r.v[prior],r.v[j]));
        if(raised && r.reference) return false;
        return visit(left^(1ULL<<j),j,prior<0?r.v[j].b:base,raised);
    }
};
int certify(const Run& r){
    if(fixedValue(r)) return 1;
    if(forcedRaise(r)){check(r.reference,"forced raise");return 2;}
    if(r.v.size()>63) return 5;
    Search s(r); bool possible=s.visit((1ULL<<r.v.size())-1,-1,0,false);
    return s.limited?5:possible?4:3;
}
void solve(vector<Run>& all){
    #pragma omp parallel for schedule(dynamic)
    for(int i=0;i<int(all.size());++i) all[i].status=certify(all[i]);
}
void save(const vector<Run>& all,const string& name){
    std::ofstream out(name+".csv");
    out<<"whole_key,reference_raise,test\n";
    for(auto& r:all) out<<r.key<<','<<r.reference<<','<<r.status<<'\n';
    out.close();check(out.good(),"raise output");
}
int main(int argc,char** argv){
    check(argc==2,"chain");std::ios::sync_with_stdio(false);
    auto all=load(argv[1]);solve(all);save(all,argv[1]);
}
