#pragma once
#include "counts.hpp"
struct Cash {I stake,gain,gap,token,outputs;};
inline void readMoney(vector<Cash>& v,const Chunk& c){
    auto b=c.col<I>(0),g=c.col<I>(1),m=c.col<I>(2),k=c.col<I>(3),n=c.col<I>(4);
    for(idx_t i=0;i<c.n();i++) v.push_back({b[i],g[i],m[i],k[i],n[i]});
}
inline vector<Cash> money(const Pool& p,string chain){
    Engine db;
    vector<Cash> v;
    db.rows(code(chain,"cash"),[&](const Chunk& c){readMoney(v,c);});
    check(v.size()==p.points.size(),"cash count");
    return v;
}
inline int flags(const Point& z,Rule r){return (z.run>>(r==D?12:0))&4095;}
struct Account {
    I stake=0,net=0,cap=0,peak=0,dd=0,first=0,gaps=0,wagers=0;
    void add(Cash c,int step){
        stake+=c.stake;
        wagers+=c.outputs;
        gaps+=c.gap;
        if(!gaps) settle(c,step);
    }
    void settle(Cash c,int step){
        cap=std::max(cap,c.stake-net);
        net+=c.gain;
        peak=std::max(peak,net);
        dd=std::max(dd,peak-net);
        if(net>0 && !first) first=step;
    }
};
using Vec=vector<int>;
using Buffer=std::ostringstream;
struct Table {
    Buffer paths,steps,uses,people;
};
struct Files {
    std::ofstream paths,steps,uses,people;
    Files(string c):paths(c+"/runs.csv"),steps(c+"/steps.csv"),uses(c+"/uses.csv"),people(c+"/people.csv"){
        paths<<"actor,rid,rule,whole_key,mask,n,span,opening,ending,wagers,stake,gaps,net,capital,peak,dd,first_hit\n";
        steps<<"actor,rid,idx,token,nxt,other,txnext\n";
        uses<<"actor,scenario,rid\n";
        people<<"actor,actions,orders,exact,scenarios,paths\n";
    }
    void append(Table& b){
        paths<<b.paths.str();
        steps<<b.steps.str();
        uses<<b.uses.str();
        people<<b.people.str();
        check(paths.good() && steps.good() && uses.good() && people.good(),"output");
    }
};
struct Scan {
    const Actor& p;
    const Cash* pay;
    I id;
    Table& table;
    map<Vec,int> ids;
    set<Vec> scenarios;
    Vec active;
    int seen=0;
    void verify(int i,Rule r,int mask){
        auto f=flags(p.x[i],r);
        check(((f&31)&~mask)==0,"missing certificate");
        check((mask&~(f>>6))==0,"impossible label");
        check(pay[i].token==p.x[i].token,"amount alignment");
    }
    int token(int i)const{return i<0?0:p.x[i].token;}
    void emit(int rid,int j,int i,int next,int other,int tx){
        table.steps<<id<<','<<rid<<','<<j<<','<<token(i)<<','<<token(next)<<','<<token(other)<<','<<token(tx)<<'\n';
    }
    void record(int rid,const Vec& v,const Account& a,int key){
        auto& dst=table.paths;
        dst<<id<<','<<rid<<','<<v[0]<<','<<key<<','<<v[1]<<','<<v.size()-4<<','<<p.x[v.back()].h-p.x[v[4]].h;
        dst<<','<<pay[v[4]].stake<<','<<pay[v.back()].stake<<','<<a.wagers<<','<<a.stake<<','<<a.gaps;
        dst<<','<<a.net<<','<<a.cap<<','<<a.peak<<','<<a.dd<<','<<a.first<<'\n';
    }
    void writeRun(int rid,const Vec& v){
        Account a;
        int key=*std::min_element(v.begin()+4,v.end());
        for(int j=4;j<int(v.size());j++) add(a,rid,v,j);
        check(a.gaps || (a.peak-a.dd<=a.net && a.cap>=pay[v[4]].stake),"cash invariant");
        record(rid,v,a,(flags(p.x[key],Rule(v[0]))&32)?key+1:0);
    }
    void add(Account& a,int rid,const Vec& v,int j){
        int next=j+1<int(v.size())?v[j+1]:-1;
        a.add(pay[v[j]],j-3);
        emit(rid,j-3,v[j],next,v[2],v[3]);
    }
    void remember(Vec& v){
        auto slot=ids.emplace(v,narrow(ids.size()+1));
        int rid=slot.first->second;
        if(slot.second) writeRun(rid,v);
        active.push_back(rid);
    }
    void appendRun(const Vec& list,int j,int n,int mask,Rule k,const Vec& next){
        int last=list[j+n-1];
        Vec v{int(k),mask,j+n<int(list.size())?list[j+n]:-1,next[p.x[last].tx]};
        v.insert(v.end(),list.begin()+j,list.begin()+j+n);
        for(int i=j;i<j+n;i++) verify(list[i],k,mask);
        remember(v);
    }
    struct Spec {Rule r; const Members& rows; const Vec& events; const vector<char>& drops;};
    int visit(const Vec& list,int j,const Spec& s,const Vec& next){
        auto& x=s.rows[list[j]+1];
        if(!x.opening){verify(list[j],s.r,0);return 1;}
        check(x.step==0,"invalid start");
        appendRun(list,j,x.size,1|s.events[x.opening]|(s.drops[x.opening]?0:2),s.r,next);
        return x.size;
    }
    void group(const Vec& v,const Spec& s,const Vec& next){
        for(int j=0;j<int(v.size());) j+=visit(v,j,s,next);
    }
    void flat(const Replay& z,Range g,const Vec& next){
        Vec seq(g.length());
        std::iota(seq.begin(),seq.end(),g.a);
        std::sort(seq.begin(),seq.end(),[&](int a,int b){return z.ranks[p.x[a].tx]<z.ranks[p.x[b].tx];});
        group(seq,{Flat,z.fm,z.f,z.drop},next);
    }
    void finish(){
        std::sort(active.begin(),active.end());
        if(scenarios.insert(active).second)
            for(int rid:active) table.uses<<id<<','<<scenarios.size()<<','<<rid<<'\n';
        active.clear();
        ++seen;
    }
    void evaluate(const Replay& z,const Vec& v,const Vec& next){
        group(v,{M,z.mm,z.m,z.drop},next);
        group(v,{D,z.dm,z.d,z.dropD},next);
        for(size_t j=1;j<p.groups.size();j++) flat(z,p.groups[j],next);
        finish();
    }
    void test(const Vec& v){
        Vec next(p.count(),-1);
        for(int i=1;i<p.count();i++) next[v[i-1]]=v[i];
        evaluate(Replay(p,v),v,next);
    }
    void done(I count){
        check(count?seen==count:seen==5,"order count mismatch");
        table.people<<id<<','<<p.count()<<','<<seen<<','<<(count>0)<<','<<scenarios.size()<<','<<ids.size()<<'\n';
    }
};
