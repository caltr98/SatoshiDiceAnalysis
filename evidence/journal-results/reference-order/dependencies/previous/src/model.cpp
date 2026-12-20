#include "model.hpp"
#include <tuple>
using std::ofstream;
struct Data {
    const I *actor,*stratum,*cell,*outcome;
    const double *log_stake,*net;
    explicit Data(const Chunk& c):actor(c.col<I>(0)),stratum(c.col<I>(1)),cell(c.col<I>(2)),
      outcome(c.col<I>(3)),log_stake(c.col<double>(4)),net(c.col<double>(5)){}
    Observation at(I i) const {
        Observation a{actor[i],stratum[i],cell[i]};
        if(a.cell)a.x.at(a.cell-1)=1;
        a.x[5]=log_stake[i];a.x[6]=net[i];
        a.y=outcome[i];
        return a;
    }
};
static void receive(Sample& r,const Chunk& chunk){
    Data d(chunk);
    for(idx_t i=0;i<chunk.n();++i)r.push_back(d.at(i));
}
static string query(const string& path,const string& endpoint){
    return "SELECT actor::BIGINT,stratum::BIGINT,if(y=1,pos-1,pos+2)::BIGINT AS cell,"+endpoint+
    "::bigint,ln(b)::DOUBLE,before_sats/100000000.0 FROM '"+path+"' WHERE "+endpoint+
    " IS NOT NULL AND before_sats IS NOT NULL AND y IS NOT NULL AND pos IS NOT NULL ORDER BY actor,stratum,i";
}
static Regression run(Engine& db,const string& path,const string& endpoint){
    Sample r;
    db.rows(query(path,endpoint),[&](const Chunk& c){receive(r,c);});
    return fit(r);
}
static X direction(int i,int j=0){
    X v{};
    if(i)v[i-1]=1;
    if(j)v[j-1]=-1;
    return v;
}
const string terms[]={"W2","W3","L1","L2","L3","log_stake","prior_net"};
const std::tuple<string,int,int> contrasts[]={
    {"L1-W1",3,0},{"L2-W2",4,1},{"L3-W3",5,2},{"L2-L1",4,3},{"L3-L2",5,4},
    {"L3-L1",5,3},{"W2-W1",1,0},{"W3-W2",2,1},{"W3-W1",2,0}};
static void write_support(ofstream& out,const string& key,const Support& s){
    out<<key<<s.n<<','<<s.identities<<','<<s.strata<<','<<s.singleton<<','<<s.constant_y<<','<<s.constant_cell<<','
       <<s.n-s.singleton<<','<<s.varying_id_y<<','<<s.varying_id_cell<<','<<s.df()<<','<<s.factor()<<'\n';
}
static void write_est(ofstream& out,const string& key,const Regression& m,const X& d,Real t){
    Real e=100*dot(d,m.beta);
    Real se=100*sqrtl(dot(d,product(m.covariance,d)));
    check(std::isfinite(e)&&std::isfinite(se)&&se>0,"invalid coefficient");
    out<<key<<','<<e<<','<<se<<','<<e-t*se<<','<<e+t*se<<'\n';
}
struct Report {
    ofstream params,support,vcov;
    explicit Report(const string& dir):params(dir+"/contrasts.csv"),support(dir+"/model_support.csv"),vcov(dir+"/vcov.csv"){
        check(params && support && vcov,"missing report destination");
        params<<std::setprecision(17)<<"sample,endpoint,term,estimate,se,low,high\n";
        support<<std::setprecision(17)<<"sample,endpoint,n,identities,strata,singleton,constant_outcome,constant_cell,informative_n,varying_y_identities,varying_cell_identities,df,factor\n";
        vcov<<std::setprecision(19)<<"sample,endpoint,term1,term2,covariance\n";
    }
    void publish(const string& key,const Regression& m) {
        const Real t=critical(m.support.identities);
        write_support(support,key,m.support);
        for(int i=0;i<K;++i)write_est(params,key+terms[i],m,direction(i+1),t);
        for(auto& [label,i,j]:contrasts)write_est(params,key+label,m,direction(i,j),t);
        for(int i=0;i<K;++i)for(int j=0;j<K;++j)vcov<<key<<terms[i]<<','<<terms[j]<<','<<m.covariance[i][j]<<'\n';
    }
};
static void analyze(Engine& db,Report& report,const string& origin,const string& name){
    for(const string col:{"change","raise","repeat_stake"}){
        std::cout<<name<<" "<<col<<std::endl;
        report.publish(name+","+col+",",run(db,origin+"/"+name+".parquet",col));
    }
}
static void models(bool base){
    const string origin=base?"R0/study":"history/study";
    Engine db;
    Report result(base?"qa/baseline":"history/study");
    for(const string sample:{"BTC_utxo","BCH_utxo","BTC_singleton","BCH_singleton"})analyze(db,result,origin,sample);
}
int main(int argc,char** argv){
    return guarded([&]{models(argc>1 && string(argv[1])=="R0");});
}
