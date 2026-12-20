#include "project.hpp"
struct Evaluation {
    const Actor& p;
    const Cash* pay;
    I actor;
    const Grid& t;
    Buffer sets,events;
    void study(Rule r,int i,int n){
        Fixed f(p,i,i+n,pay,t);
        string key=std::to_string(actor)+","+std::to_string(r)+","+std::to_string(i+1);
        sets<<key; f.summary(sets);
        if(!f.gaps) thresholds(key,f);
    }
    void thresholds(const string& key,Fixed& f){
        for(int i=0,j;i<34 && f.curve[i].hits;i=j){
            for(j=i+1;j<34 && f.curve[j].same(f.curve[i]);j++){}
            events<<key;f.thresholds(events,i,j);
        }
    }
    void scope(Rule r,const Members& z,int a,int b){
        for(int i=a;i<b;i++) if(z[i+1].opening==i+1 && (flags(p.x[i],r)&32)) study(r,i,z[i+1].size);
    }
    void run(){
        Replay v(p,identity(p.count()));
        scope(Flat,v.fm,p.count(),p.size);
        scope(M,v.mm,0,p.count());
        scope(D,v.dm,0,p.count());
    }
};
struct Capture {
    std::ofstream a,b;
    Grid grid;
    Capture(string c):a(c+"/stable.csv"),b(c+"/ranges.csv"){
        a<<"actor,rule,whole_key,variants,relaxed,gaps,stake,recorded,start_min,start_max,end_min,end_max,unit_min,unit_max,capital_min,capital_max,peak_min,peak_max,dd_min,dd_max\n";
        b<<"actor,rule,whole_key,lo,hi,certain,best_num,best_den,worst_num,worst_den,early,late\n";
        load(c);
    }
    void load(string c){
        std::ifstream in(c+"/grid.csv"); string s;
        std::getline(in,s);
        for(auto& t:grid){std::getline(in,s);t=std::stoll(s.substr(s.find(',')+1));}
        check(grid[0]==0&&grid[33]==100000000000000LL,"targets");
    }
    void study(const Pool& p,const Cash* cash,const Work& w){
        Actor x(p,w);
        if(x.count()<2) return;
        Evaluation z{x,cash+w.start,w.actor,grid};
        z.run();
        append(z);
    }
    void append(Evaluation& z){
        #pragma omp critical
        {a<<z.sets.str();b<<z.events.str();}
    }
};
void run(string c){
    Pool p;fetch(p,c);
    auto cash=money(p,c);
    Capture dst(c);
    #pragma omp parallel for schedule(dynamic)
    for(int i=0;i<int(p.jobs.size());i++) dst.study(p,cash.data(),p.jobs[i]);
}
int main(int argc,char** argv){
    return guarded([&]{check(argc==2,"chain");run(argv[1]);});
}
