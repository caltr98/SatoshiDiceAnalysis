#include "match.hpp"
#include <iostream>
#include <set>
using std::pair;
using Score=std::tuple<int,int,Rational>;

// Independent oracle. Enumerate partial injective maps on actual bets
// with rational arithmetic and no grouping, flow or dual potentials.
struct Oracle {
    Boundary& step;
    int mid;
    vector<bool> used;
    vector<Score> answers;
    Rational target(int i,int j) const {
        auto a=step.bets[i],x=step.bets[j],f=step.bets[step.path[i].first];
        Rational next=Rational(x.n)/x.d-1;
        if(step.rule==Flat) return a.b;
        if(step.rule==M) return a.y?Rational(f.b):Rational(a.b)*a.n/a.d/next;
        int level=std::max(1,step.path[i].level+(a.y?-1:1));
        return level*Rational(f.b)*(Rational(f.n)/f.d-1)/next;
    }
    Score add(const Score& s,int i,int j) const {
        auto [negative,switches,loss]=s;
        Rational delta=abs(Rational(step.bets[j].b)/target(i,j)-1);
        return {negative-1,switches+(step.bets[i].game!=step.bets[j].game),loss+delta};
    }
    void attempt(int i,int j,const Score& s) {
        if(used[j] || !step.bets[j].valid(step.rule)) return;
        auto next=add(s,i,j);
        if(std::get<2>(next)-std::get<2>(s)>Rational(1)/20) return;
        used[j]=true; enumerate(i+1,next); used[j]=false;
    }
    void enumerate(int i,const Score& s) {
        if(i==mid) return answers.push_back(s);
        enumerate(i+1,s);
        if(step.bets[i].valid(step.rule))
            for(int j=mid;j<int(used.size());++j) attempt(i,j,s);
    }
    Score selected(int start) {
        Score found{};
        for(int i=start;i<mid;++i) if(int j=step.path[i].next;j>=0) {
            assert(!used[j]); used[j]=true; found=add(found,i,j);
        }
        return found;
    }
    static bool earlier(const Score& a,const Score& b) {
        if(mode!=Accuracy) return a<b;
        auto [n,x,e]=a; auto [m,y,f]=b;
        return std::tie(n,e,x)<std::tie(m,f,y);
    }
    void check(int start) {
        enumerate(start,{}); std::sort(answers.begin(),answers.end(),earlier);
        step.match(start,mid,used.size());
        assert(selected(start)==answers.front());
        assert(step.result.multiple==(answers.size()>1 && std::get<0>(answers[0])==std::get<0>(answers[1])));
        assert(step.result.tied==(answers.size()>1 && answers[0]==answers[1]));
    }
};
int tests=0;
void run(vector<Bet> bets,int start,int mid,Rule rule) {
    vector<Trail> path;
    for(int i=0;i<int(bets.size());++i) path.push_back({i>=start && i<mid ? i-start:i,i<mid?2:1});
    for(int i=0;i<int(bets.size());++i) {bets[i].left=bets.size()-i;bets[i].right=i+1;}
    Boundary step{bets,path,rule};
    Oracle{step,mid,vector<bool>(bets.size()),{}}.check(start);
    ++tests;
}
Bet bet(int seq,int game,int stake,int m,int y=0) {return {1,seq,0,0,game,stake,m,1,y};}
void test(int a,int b,int c,int d,Rule rule) {
    const vector<Bet> left={bet(1,1,100,2),bet(1,2,100,3),bet(1,1,104,2,1),bet(1,2,100,3,1),bet(1,1,100,2,-1)};
    const vector<Bet> right={bet(2,1,100,2),bet(2,2,100,3),bet(2,1,105,2),bet(2,2,150,3),bet(2,1,200,2),bet(2,1,95,2),bet(2,1,106,2),bet(2,2,101,3,1)};
    vector<Bet> v={left.at(a),left.at(b),right.at(c),right.at(d)};
    run(v,0,2,rule);
    v.insert(v.begin(),{bet(0,2,50,3),bet(0,1,100,2)}); run(v,2,4,rule);
}
void extras(Rule rule) {
    auto u=bet(1,1,100,2),v=bet(1,2,100,3),x=bet(2,1,100,2),y=bet(2,2,100,3);
    run({u,u,v,x,y,y},0,3,rule);
    run({u,v,bet(1,1,105,2),y,x,bet(2,2,105,3)},0,3,rule);
    run({u,u,x},0,2,rule); run({v,y,y},0,1,rule);
    run({u,bet(1,1,105,2),bet(2,1,105,2),bet(2,1,95,2)},0,2,rule);
}
int main() {
    for(auto v:{Original,Reverse,Hash,Accuracy}) for(auto rule:{Flat,M,D}) {
        mode=v;
        for(int a=0;a<5;++a) for(int b=0;b<5;++b)
            for(int c=0;c<8;++c) for(int d=0;d<8;++d) test(a,b,c,d,rule);
        extras(rule);
    }
    std::cout<<tests<<" exhaustive comparisons passed\n";
}
