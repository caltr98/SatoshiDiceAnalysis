#include "../../read_ledger.h"
#include <unordered_set>
unordered_set<Id> tx, addr;

void add(Text side){
    while(!side.empty()){
        auto item=field(side,';');
        addr.insert(number(item));
    }
}

void parse(Text row){
    auto h=field(row,':');
    field(h,','); field(h,',');
    tx.insert(number(h));
    add(field(row,':'));
    add(row);
}

void extract(string name, const unordered_set<Id>& need){
    ifstream in("chain-inputs/map"+name+"2Ids.csv");
    ofstream out(name+".csv");
    string s;
    while(getline(in,s)){Text v=s;auto a=field(v,',');if(need.count(number(v))||a.substr(0,5)=="1bank")out<<s<<'\n';}
    if(!in.eof()||!out)throw runtime_error("map");
}

int main(){
    ifstream in("targets.txt");
    string s;
    while(getline(in,s))parse(s);
    extract("Addr",addr);
    extract("TxHash",tx);
}
