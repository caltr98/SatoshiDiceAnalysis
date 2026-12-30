#include "../../read_ledger.h"
#include <array>
array<Id,65536> targets{};
size_t first;

void load() {
    ifstream list("../../../btc-service-extension/btc-target-address-ids.tsv");
    Id id; string addr;
    while (list >> id >> addr) targets.at(id%65536)=id;
    if (count_if(targets.begin(),targets.end(),[](Id v){return v!=0;})!=27) throw runtime_error("targets");
}

bool match(Text side){
    while(!side.empty()){
        Text entry=field(side,';');
        auto a=number(entry);
        if(a>0 && targets[a%65536]==a)return true;
    }
    return false;
}

bool relevant(Text row){
    field(row,':');
    Text inputs=field(row,':');
    return match(inputs)||match(row);
}

void scan(size_t begin,size_t end,int part){
    ofstream out("part"+to_string(part));
    each_line(max(first,begin),end,[&](Text tx){if(relevant(tx))out<<tx<<'\n';});
    out.close();
    if(!out)throw runtime_error("write");
}

bool in_range(Text h){
    field(h,',');
    return number(h)>=306728;
}

int main(){
    load();
    attach_ledger();
    first=boundary(0,bytes,in_range);
    blocks(bytes,scan);
    cerr<<"complete\n";
}
