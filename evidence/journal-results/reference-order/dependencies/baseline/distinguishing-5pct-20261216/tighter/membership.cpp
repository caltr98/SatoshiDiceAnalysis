#include "membership.hpp"
#include <sstream>
struct Output {
    std::ostringstream stream;
    void line(const History& h,int i,Rule r){
        auto& c=h.cells[h.key(i,r)];
        c.validate();
        if(!(c.hi|c.any)) return;
        stream<<h.p.x[i].token<<','<<int(r)<<','<<c.lo<<','<<c.hi<<','<<c.all<<','<<c.any<<','<<c.same<<','<<c.start<<','<<c.root<<','<<c.canStart<<'\n';
    }
    void dump(const History& h){
        for(int i=0;i<h.p.count();i++){line(h,i,M);line(h,i,D);}
        for(int i=h.p.count();i<h.p.size;i++) line(h,i,Flat);
    }
};
struct Files {
    std::ofstream steps,actors;
    Files(string chain):steps(chain+"/steps.csv"),actors(chain+"/counts.csv"){
        steps<<"token,rule,lo,hi,always_seen,ever_seen,whole,force_start,root,can_start\n";
        actors<<"actor,exact,orders";
        for(int i=0;i<9;i++) actors<<",l"<<i<<",h"<<i;
        actors<<"\n";
    }
    void append(I actor,const History& h,Output& out){
        steps<<out.stream.str();
        actors<<actor<<','<<h.exact<<','<<h.scans;
        for(int i=0;i<9;i++) actors<<','<<h.mn[i]<<','<<h.mx[i];
        actors<<'\n';
        check(steps.good()&&actors.good(),"write error");
    }
};
void process(const Pool& p,const Work& w,Files& files){
    Actor a(p,w);
    if(a.count()<2) return;
    History h(a);
    analyze(h);
    Output out;
    out.dump(h);
    #pragma omp critical
    files.append(w.actor,h,out);
}
void chain(string name){
    Pool p;
    fetch(p,name);
    Files files(name);
    #pragma omp parallel for schedule(dynamic)
    for(int i=0;i<int(p.jobs.size());i++) process(p,p.jobs[i],files);
}
int main(int argc,char** argv){
    return guarded([&]{check(argc==2,"chain");chain(argv[1]);});
}
