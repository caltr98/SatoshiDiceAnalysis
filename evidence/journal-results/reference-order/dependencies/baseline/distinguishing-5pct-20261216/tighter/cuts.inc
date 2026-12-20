    // Without an internal break every history visiting one vertex must
    // visit this whole component. A run with no evidence needs an ordinary
    // internal successor for every vertex but its last, and dually for first.
    bool indivisible(int a,int b)const{
        for(int i=a;i<b;i++) for(int j:g.out[i])
            if(a<=j && j<b && (mask(i,j)&1)) return false;
        return true;
    }
    int forced(const vector<vector<int>>& arcs,int a,int b)const{
        int end=-1;
        for(int i=a;i<b;i++) if(std::none_of(arcs[i].begin(),arcs[i].end(),[&](int j){return a<=j&&j<b;})){
            if(end!=-1) return -2;
            end=i;
        }
        return end;
    }
    void constrain(Reach& r,int a,int b,vector<char>& first,vector<char>& last)const{
        int x=forced(r.ordinary.prev,a,b),y=forced(r.ordinary.next,a,b);
        for(int i=a;i<b;i++){
            first[i]=x==-1||i==x; last[i]=y==-1||i==y;
            r.from[i]&=first[i]; r.to[i]&=last[i];
        }
    }
    void restrictEdges(Reach& r)const{
        vector<char> first(g.size,1),last(g.size,1);
        for(int i=0;i<g.size;i=g.high[i]+1) if(g.high[i]>i && indivisible(i,g.high[i]+1))
            constrain(r,i,g.high[i]+1,first,last);
        trim(r,first,last);
    }
    void trim(Reach& r,const vector<char>& first,const vector<char>& last)const{
        Links reduced(g.size);
        for(int i=0;i<g.size;i++) for(int j:r.ordinary.next[i])
            if(g.low[i]==g.low[j] || (last[i] && first[j])) reduced.add(i,j);
        r.ordinary=std::move(reduced);
    }
    void wholeEvidence(vector<char>& plain){
        vector<char> forcedRun(g.size);
        for(int i=0;i<g.size;i++) if(cell(i).same && !plain[i]) forcedRun[root(i)]=1;
        for(int i=0;i<g.size;i++) if(cell(i).same && forcedRun[root(i)]) plain[i]=0;
    }
