#pragma once
#include "data.hpp"

// Split each projected history at the cuts fixed in all linear extensions.
// A boundary inside a connected component of incomparable elements can move.
struct Order {
    const Actor& actor;
    const Point* x;
    int size;
    vector<vector<int>> out,in;
    vector<int> first,last;
    vector<int> low,high;
    Order(const Actor& person,Range scope):actor(person),x(actor.x+scope.a),size(scope.length()),
        out(size),in(size),low(size),high(size) {
        for(int i=0;i<size;) i=block(i);
        for(int i=0;i<size;i++) check(x[i].fixed==(low[i]==high[i]),"fixed position disagreement");
    }
    bool before(int i,int j) const {return actor.precedes(x[i].tx,x[j].tx);}
    bool minimal(int i) const {return in[i].empty();}
    void arc(int i,int j) {
        out[i].push_back(j);
        in[j].push_back(i);
    }
    int boundary(int i) const {
        int end=i+1;
        while(end<size && x[end].h==x[i].h) ++end;
        return end;
    }
    int block(int i) {
        int end=boundary(i);
        vector<vector<int>> below(end-i);
        for(int a=i;a<end;++a) for(int b=a+1;b<end;++b) if(before(a,b)) below[a-i].push_back(b);
        join(i,end,below);
        return end;
    }
    void join(int i,int end,const vector<vector<int>>& below) {
        vector<int> far(end-i);
        for(int a=i;a<end;++a) far[a-i]=fan(i,a,end,below);
        for(int j=i;j<end;) j=component(i,j,far);
        bridge(i,end,below);
    }
    int component(int offset,int j,const vector<int>& far) {
        int end=j;
        for(int k=j;k<=end;++k) end=std::max(end,far[k-offset]);
        for(int k=j;k<=end;k++) {low[k]=j; high[k]=end;}
        return end+1;
    }
    // A comparable pair can be consecutive iff it is a cover. Both directions
    // are possible for an incomparable pair. Use the full path closure.
    int fan(int offset,int i,int end,const vector<vector<int>>& below) {
        vector<char> relation(end-offset);
        for(int v:below[i-offset]) relation[v-offset]=1;
        for(int v:below[i-offset]) if(relation[v-offset]==1) cover(i,v,offset,below,relation);
        return incomparable(i,end,offset,relation);
    }
    void cover(int i,int v,int offset,const vector<vector<int>>& below,vector<char>& relation) {
        arc(i,v);
        for(int u:below[v-offset]) relation[u-offset]=2;
    }
    int incomparable(int i,int end,int offset,const vector<char>& relation) {
        int far=i;
        for(int v=i+1;v<end;v++) if(!relation[v-offset]) { arc(i,v); arc(v,i); far=v; }
        return far;
    }
    void bridge(int start,int end,const vector<vector<int>>& below) {
        vector<char> child(end-start);
        for(auto& row:below) for(int v:row) child[v-start]=true;
        for(int i=start;i<end;++i) if(!child[i-start]) link_minimum(i,start);
        last.clear();
        for(int i=start;i<end;++i) if(below[i-start].empty()) last.push_back(i);
    }
    void link_minimum(int i,int start) {
        if(!start) first.push_back(i);
        for(int j:last) arc(j,i);
    }
    bool left_cut(int i) const {return low[i]==i;}
    bool right_cut(int i) const {return high[i]==i;}
};
