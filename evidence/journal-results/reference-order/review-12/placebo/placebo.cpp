// Reuse the release's matching and raise routines without intermediate CSVs.
#include "matching.hpp"
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <tuple>
#include <random>
#include <numeric>
#include <omp.h>
#include <sys/file.h>
#include <unistd.h>
#include <fcntl.h>
using std::string;
void check(bool ok,const char* why){if(!ok) throw std::runtime_error(why);}
bool within(I b,Target target,I tolerance) {
    auto diff=Wide(b)*target.den-target.num;
    if(diff<0) diff=-diff;
    return target.den>0 && diff*100<=target.num*tolerance;
}
// The search uses membership and size only. Compare exact state fields after hashing.
struct Entry {unsigned long long left=0, state=0;};
struct States {
    vector<Entry> items;
    size_t occupied=0;
    size_t size() const {return occupied;}
    static uint64_t mix(uint64_t a) {
        a=(a^(a>>30))*0xbf58476d1ce4e5b9ULL;
        a=(a^(a>>27))*0x94d049bb133111ebULL;
        return a^(a>>31);
    }
    bool insert(Entry e) {
        size_t mask=items.size()-1, i=mix(e.left ^ (e.state*0x9e3779b97f4a7c15ULL))&mask;
        while(items[i].left && (items[i].left!=e.left||items[i].state!=e.state)) i=(i+1)&mask;
        if(items[i].left) return false;
        items[i]=e;++occupied;return true;
    }
    void grow() {
        auto old=std::move(items);occupied=0;
        items.assign(old.empty()?32:old.size()*2,{});
        for(auto e:old) if(e.left) insert(e);
    }
    std::pair<int,bool> emplace(uint64_t left,int p,int f,int level,bool up) {
        assert(left && p>=-1 && p<63 && f>=-1 && f<63 && level>0 && level<128);
        uint64_t state=(p+1)|((f+1)<<6)|(level<<12)|(int(up)<<19);
        if(occupied*2>=items.size()) grow();
        return {0,insert({left,state})};
    }
};
#include "raise.hpp"

using Positions=vector<int>;
using Key=std::tuple<int,int,int>;
using Blocks=std::map<Positions,Positions>;
struct Meta{int h,pos,paid,regime,shared,y;};
struct Group {int offset,n,width;};
struct Cache {Positions state,links;};
struct Tx {int i,j,end;Cache memory[2];};
struct Data {
    mutable vector<std::map<Positions,int>*> hard;
    vector<Bet> bets;
    vector<Meta> info;
    vector<Trail> path;
    vector<Key> dependencies;
    Positions cuts,starts;
    vector<Group> groups;
    vector<vector<Tx>> work;
    long fixedGroups=0,fixedBets=0,fixedPlayers=0,allGroups=0;
};
void appendBet(Data& x, Bet a, Meta m){
    if(x.bets.empty() || a.actor!=x.bets.back().actor) x.cuts.push_back(x.bets.size());
    else assert(a.seq>x.bets.back().seq || (a.seq==x.bets.back().seq && a.index>x.bets.back().index));
    m.y=a.y; x.bets.push_back(a); x.info.push_back(m);
}
void readBets(Data& x,const string& chain){
    std::ifstream in(chain+".bets"); Bet a;Meta m;
    while(in>>a.actor>>a.seq>>a.id>>a.index>>a.game>>a.b>>a.n>>a.d>>a.y>>m.h>>m.pos>>m.paid>>m.regime>>m.shared) appendBet(x,a,m);
    assert(in.eof() && !x.bets.empty());
    x.cuts.push_back(x.bets.size()); x.path.resize(x.bets.size());
}
void readEdges(Data& x,const string& chain){
    std::ifstream in(chain+".edges");int h,a,b;
    while(in>>h>>a>>b) x.dependencies.emplace_back(h,a,b);
    assert(in.eof() && !x.dependencies.empty() && std::is_sorted(x.dependencies.begin(),x.dependencies.end()));
}
int stopTx(const Data& x,int i,int stop) {
    int j=i+1;
    while(j<stop && x.bets[j].seq==x.bets[i].seq) ++j;
    return j;
}
void addUnit(const Data& x,Blocks& blocks,int i,int j) {
    if(x.info[i].y<0 || !x.info[i].paid) return;
    Positions key{x.info[i].shared};
    for(int k=i;k<j;++k) key.push_back(x.info[k].regime);
    blocks[key].push_back(i);
}
void addTx(const Data& x,Blocks& blocks,int i,int j) {
    if(x.info[i].shared) return addUnit(x,blocks,i,j);
    for(int k=i;k<j;++k) addUnit(x,blocks,k,k+1);
}
bool constant(const Data& x,const Positions& indices,int w) {
    for(int i:indices) for(int j=0;j<w;++j)
        if(x.info[i+j].y!=x.info[indices.front()+j].y) return false;
    return true;
}
void addGroup(Data& x,const Positions& indices,int w) {
    x.allGroups++;
    if(constant(x,indices,w)){x.fixedGroups++;x.fixedBets+=w*indices.size();return;}
    x.groups.push_back({int(x.starts.size()),int(indices.size()),w});
    x.starts.insert(x.starts.end(),indices.begin(),indices.end());
}
void addStep(Data& x,Blocks& blocks,vector<Tx>& work,int i,int j,int end) {
    addTx(x,blocks,i,j);
    if(j<end && x.bets[i].seq+1==x.bets[j].seq) work.push_back({i,j,stopTx(x,j,end)});
}
void addActor(Data& x,int begin,int end) {
    Blocks blocks;size_t before=x.groups.size();vector<Tx> steps;
    for(int i=begin,j;i<end;i=j) {j=stopTx(x,i,end); addStep(x,blocks,steps,i,j,end);}
    for(auto& [key,indices]:blocks) addGroup(x,indices,key.size()-1);
    x.fixedPlayers+=before==x.groups.size();x.work.push_back(std::move(steps));
}
void prepare(Data& x,const string& chain) {
    readBets(x,chain);readEdges(x,chain);x.hard.resize(x.bets.size());
    for(size_t a=1;a<x.cuts.size();++a) addActor(x,x.cuts[a-1],x.cuts[a]);
}
int index(std::mt19937_64& rng,uint64_t n) {
    auto threshold=(-n)%n;auto r=rng();
    while(r<threshold) r=rng();
    return r%n;
}
void exchange(Data& x,int a,int b,int w){
    for(int k=0;k<w;++k) std::swap(x.bets[a+k].y,x.bets[b+k].y);
}
void shuffle(Data& x,int seed) {
    std::mt19937_64 rng(seed);
    for(size_t i=0;i<x.bets.size();++i) x.bets[i].y=x.info[i].y;
    if(seed) for(auto [o,n,w]:x.groups) for(int j=n-1;j>0;--j)
        exchange(x,x.starts[o+j],x.starts[o+index(rng,j+1)],w);
}
void verifyGroup(const Data& x,Group g) {
    int sum=0;
    for(int j=0;j<g.n;++j) for(int k=0;k<g.width;++k){
        int i=x.starts[g.offset+j]+k;sum+=x.info[i].y-x.bets[i].y;
    }
    assert(sum==0);
}
struct Totals {
    I candidates=0, gaps=0, no=0, uncertain=0, retained=0,bets=0,players=0;
    void merge(const Totals& t) {
        candidates+=t.candidates;gaps+=t.gaps;no+=t.no;uncertain+=t.uncertain;
        retained+=t.retained;bets+=t.bets;players+=t.players;
    }
};
void saveState(Positions& key,Boundary& s,int i){
    key.push_back(s.bets[i].y);key.push_back(s.path[i].first);
    if(s.rule==D) key.push_back(s.path[i].level);
}
void recompute(Boundary& s,Tx& t,Cache& c,Positions state) {
    s.match(t.i,t.j,t.end);c.state=std::move(state);c.links.clear();
    for(int k=t.i;k<t.j;++k) c.links.push_back(s.path[k].next);
}
void compare(Boundary& s,Tx& t) {
    if(t.end-t.i==2) return s.direct(t.i,t.j);
    auto& c=t.memory[s.rule-2];Positions state;state.reserve(3*(t.j-t.i));
    for(int k=t.i;k<t.j;++k) saveState(state,s,k);
    if(c.state!=state) return recompute(s,t,c,std::move(state));
    for(int k=t.i;k<t.j;++k) if(int j=c.links[k-t.i];j>=0) s.link(k,j);
}
void dependencies(const Data& x,const Positions& ids,Run& r,int j){
    auto b=x.info[ids[j]];
    for(int k=j-1;k>=0 && x.info[ids[k]].h==b.h;--k)
        if(std::binary_search(x.dependencies.begin(),x.dependencies.end(),Key{b.h,x.info[ids[k]].pos,b.pos}))
            r.edges.emplace_back(k,j);
}
int memoSearch(const Data& x,const Positions& ids,Run& r,Rule rule) {
    auto& cache=x.hard[ids.front()];Positions key{int(rule)};
    for(int i:ids) key.push_back(x.bets[i].y?i+1:-i-1);
    if(cache && cache->count(key)) return cache->at(key);
    int status=search(r,rule);
    if(status==5 && ids.size()<=63){if(!cache) cache=new std::map<Positions,int>;cache->emplace(std::move(key),status);}
    return status;
}
int classify(const Data& x,const Positions& ids,Run& r,Rule rule){
    validate(r,rule);
    if(fixedValue(r) || fixedByOdds(r,rule)) return 1;
    if(ids.size()<=63) for(int j=1;j<int(ids.size());++j) dependencies(x,ids,r,j);
    return memoSearch(x,ids,r,rule);
}
void appendStep(const Data& x,int i,Run& r,Positions& ids){
    auto& a=x.bets[i];ids.push_back(i);
    Step b{x.info[i].h,a.b,a.y,a.n,a.d};
    if(!r.v.empty()) r.reference|=rose(r.v.back(),b);
    r.v.push_back(b);
}
void tally(Totals& t,const Run& r,int status){
    if(status>=4) ++t.uncertain;
    else if(!r.reference) ++t.no;
    else {++t.retained;t.bets+=r.v.size();}
}
void record(const Data& x,Rule k,int first,Totals& t){
    Run r{};Positions ids;++t.candidates;
    for(int i=first;i>=0;i=x.path[i].next){
        if(!x.info[i].paid){++t.gaps;return;}
        appendStep(x,i,r,ids);
    }
    tally(t,r,classify(x,ids,r,k));
}
void player(Data& x,Rule k,int a) {
    Boundary s{x.bets,x.path,k};
    int lo=x.cuts[a],hi=x.cuts[a+1];
    for(int i=lo;i<hi;++i)x.path[i]={i};
    for(auto& step:x.work[a]) compare(s,step);
}
void countOpenings(const Data& x,Rule k,int i,Totals& t,vector<char>& retained) {
    if(x.path[i].first!=i || x.path[i].next<0) return;
    auto before=t.retained;record(x,k,i,t);retained[i]=before<t.retained;
}
Totals collect(const Data& x,Rule k,vector<char>& retained){
    vector<Totals> workers(omp_get_max_threads());Totals totals;
    #pragma omp parallel for schedule(dynamic,32)
    for(int i=0;i<int(x.bets.size());++i) countOpenings(x,k,i,workers[omp_get_thread_num()],retained);
    for(auto& t:workers) totals.merge(t);
    return totals;
}
void solveAll(Data& x,Rule k) {
    #pragma omp parallel for schedule(dynamic)
    for(int a=0;a<int(x.work.size());++a) player(x,k,a);
}
Totals evaluate(Data& x,Rule k){
    double t=omp_get_wtime();solveAll(x,k);std::cerr<<"match "<<k<<" "<<omp_get_wtime()-t<<std::endl;
    vector<char> retained(x.bets.size());auto totals=collect(x,k,retained);
    for(size_t a=1;a<x.cuts.size();++a)
        totals.players+=std::count(retained.begin()+x.cuts[a-1],retained.begin()+x.cuts[a],1)>0;
    std::cerr<<"total "<<k<<" "<<omp_get_wtime()-t<<std::endl;return totals;
}
void emit(std::ofstream& out,int seed,Rule rule,const Totals& t) {
    assert(t.candidates==t.gaps+t.no+t.uncertain+t.retained);
    out<<seed<<','<<rule<<','<<t.candidates<<','<<t.gaps<<','<<t.no<<','<<t.uncertain<<','<<t.retained<<','<<t.bets<<','<<t.players<<std::endl;
    check(out.good(),"output");
}
void audit(const Data& x,const string& name){
    std::ofstream out(name+"-groups.csv");
    out<<"chain,players,fixed_players,groups,fixed_groups,fixed_bets,mutable_bets,unknown_or_incomplete\n";
    long count=0;for(auto [o,n,w]:x.groups) count+=n*w;
    out<<name<<','<<x.work.size()<<','<<x.fixedPlayers<<','<<x.allGroups<<','<<x.fixedGroups<<','<<x.fixedBets<<','<<count<<','<<x.bets.size()-count-x.fixedBets<<std::endl;
    check(out.good(),"group output");
}
void experiment(Data& x,std::ofstream& out,int seed) {
    shuffle(x,seed);
    for(auto g:x.groups)verifyGroup(x,g);
    for(auto rule:{M,D}) emit(out,seed,rule,evaluate(x,rule));
}
void run(Data& x,std::ofstream& out,int fd,int seed) {
    check(flock(fd,LOCK_EX)==0,"lock");double t=omp_get_wtime();
    experiment(x,out,seed);
    std::cerr<<seed<<" seconds "<<omp_get_wtime()-t<<std::endl;
    check(flock(fd,LOCK_UN)==0,"unlock");usleep(25000);
}
void start(const string& chain,int fd) {
    Data x;check(flock(fd,LOCK_EX)==0,"lock");prepare(x,chain);audit(x,chain);
    std::ofstream out(chain+"-counts.csv");
    out<<"seed,rule,candidates,missing,no_raise,unresolved,retained,bets,players\n";
    for(int seed=0;seed<=99;++seed) run(x,out,fd,seed);
    for(auto cache:x.hard)delete cache;
}
int main(int argc,char** argv){
    assert(argc==2);std::ios::sync_with_stdio(false);
    int fd=open("../../heavy.lock",O_RDONLY);assert(fd>=0);
    start(argv[1],fd);close(fd);
}
