#include "../../read_ledger.h"
#include <unordered_set>
#include <array>
unordered_set<Id> sources, parents, oldtargets;
size_t outpoints=0;
array<bool,65536> possible{};
size_t late,early,endearly;

void gather(Text items,bool input){
    while(!items.empty()){
        Text e=field(items,';');auto a=number(e);
        if(input){number(e);parents.insert(number(e));++outpoints;}
        else sources.insert(a);
    }
}

void add_sweep(Text row){
    auto h=field(row,':'); field(h,',');
    auto b=number(h); Text ins=field(row,':');
    if(b<=414707||ins.empty())return;
    if(Text(ins.substr(0,ins.find(','))).size()==0)return;
    for(auto a:oldtargets)if(ins.substr(0,ins.find(','))==to_string(a)){gather(ins,true);gather(row,false);break;}
}

void load_sources(){
    ifstream addr("Addr.csv"),txs("targets.txt");
    string s;
    while(getline(addr,s)){Text v=s;auto a=field(v,',');if(a.substr(0,5)=="1bank")sources.insert(number(v));}
    while(getline(txs,s))add_sweep(s);
    for(auto a:sources)possible[a%65536]=true;
}

void setup(){
    ifstream ids("ids.tsv"); Id a;string addr;
    while(ids>>a>>addr)oldtargets.insert(a);
    load_sources();
    if(outpoints!=1044||parents.size()!=878)throw runtime_error("sweep inputs or parent transactions");
    oldtargets={3523985,3524166,3524641,3525858,3526418,3534955,3542581,3557467};
}

bool hits(Text items,const unordered_set<Id>& need,bool fast){
    while(!items.empty()){
        Text item=field(items,';');auto a=number(item);
        if(a>0 && (!fast||possible[a%65536])&&need.count(a))return true;
    }
    return false;
}

const unordered_set<Id> first_sender{153134980};
bool relevant(Text row){
    auto h=field(row,':');auto ins=field(row,':');
    if(h.data()>=ledger+late)return hits(ins,sources,true)||hits(row,first_sender,false);
    field(h,',');number(h);auto id=number(h);
    if(parents.count(id))return true;
    return h.data()>=ledger+early&&h.data()<ledger+endearly&&(hits(ins,oldtargets,false)||hits(row,oldtargets,false));
}

void chunk(size_t start,size_t stop,ofstream& out){
    each_line(start,stop,[&](Text tx){if(relevant(tx))out<<tx<<'\n';});
    auto addr=(uintptr_t)(ledger+start)&~uintptr_t(4095);
    madvise((void*)addr,ledger+stop-(char*)addr,MADV_DONTNEED);
}

void scan(size_t begin,size_t end,int part){
    ofstream out("trace"+to_string(part));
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
    early=start_block(278145);endearly=start_block(306728);late=start_block(414707);
    blocks(bytes,scan);
    cerr<<"complete "<<sources.size()<<" sources\n";
}
