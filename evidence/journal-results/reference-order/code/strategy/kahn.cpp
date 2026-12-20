#include <cassert>
#include <functional>
#include <iostream>
#include <map>
#include <queue>
#include <vector>

// The exported relation already includes paths through intervening transactions.
struct Block {
    struct Node { int predecessors=0; std::vector<int> children; };
    std::map<int,Node> nodes;
    std::priority_queue<int,std::vector<int>,std::greater<int>> available;
    int actor,height,seq=0;

    void add(int p,int q) {
        nodes[p];
        if(q<0) return;
        nodes[p].children.push_back(q);
        nodes[q].predecessors++;
    }
    void visit(int p) {
        available.pop();
        std::cout << actor << ' ' << height << ' ' << p << ' ' << ++seq << '\n';
        for(int q:nodes[p].children)
            if(--nodes[q].predecessors==0) available.push(q);
    }
    void sort() {
        for(auto& [p,node]:nodes)
            if(!node.predecessors) available.push(p);
        while(!available.empty()) visit(available.top());
        assert(seq==int(nodes.size()));
    }
    void accept(int a,int h,int p,int q) {
        if(a!=actor || h!=height) {
            sort();
            *this=Block{{},{},a,h};
        }
        add(p,q);
    }
};
int main(){
    int a,h,p,q;
    Block block{};
    while(std::cin>>a>>h>>p>>q) block.accept(a,h,p,q);
    block.sort();
    return std::cin.eof() && std::cout.good() ? 0 : 1;
}
