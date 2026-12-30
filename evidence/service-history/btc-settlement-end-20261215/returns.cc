#include "../../read_ledger.h"
#include <unordered_set>
#include <array>
unordered_set<Id> sources, parents, oldtargets;
array<bool,65536> possible{};
size_t late,early,endearly;

void setup(){
    ifstream input("targets.txt");
    string s;
    while(getline(input,s)){
        Text row=s;auto h=field(row,':');field(h,',');
        if(number(h)>414702){Text ins=field(row,':');while(!ins.empty()){auto item=field(ins,';');sources.insert(number(item));}}
    }
    for(auto a:sources)possible[a%65536]=true;
}

bool hits(Text items,const unordered_set<Id>& need,bool fast){
    while(!items.empty()){
        Text item=field(items,';');auto a=number(item);
        if(a>0 && (!fast||possible[a%65536])&&need.count(a))return true;
    }
    return false;
}


void inspect(Text row,ofstream& out){
    Text h=field(row,':');field(row,':');
    if(h.data()<ledger+late||!hits(row,sources,true))return;
    Id stamp=number(h),b=number(h),id=number(h);
    while(!row.empty()){auto item=field(row,';');Id a=number(item);if(sources.count(a))out<<id<<','<<stamp<<','<<b<<','<<a<<','<<number(item)<<'\n';}
}

void chunk(size_t start,size_t stop,ofstream& out){
    each_line(start,stop,[&](Text tx){inspect(tx,out);});
    auto addr=(uintptr_t)(ledger+start)&~uintptr_t(4095);
    madvise((void*)addr,ledger+stop-(char*)addr,MADV_DONTNEED);
}

void scan(size_t begin,size_t end,int part){
    ofstream out("returns"+to_string(part));
    while(begin<end){auto stop=begin+(1ULL<<26)<end?after_line(begin+(1ULL<<26)):end;chunk(begin,stop,out);begin=stop;}
    out.close();
    if(!out)throw runtime_error("write");
}

size_t start_block(Id block){
    return boundary(0,bytes,[&](Text h){field(h,',');return number(h)>=block;});
}

int main(){
    setup();
    attach_ledger();
    late=start_block(414702);
    blocks(bytes,scan);
    cerr<<"complete "<<sources.size()<<" sources\n";
}
