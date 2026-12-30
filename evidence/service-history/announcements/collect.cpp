#include <algorithm>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <process.h>
#include <string>
#include <thread>
#include <stdexcept>
using namespace std::chrono_literals;
namespace fs = std::filesystem;
using std::string;
string topic,base,nav;
void thread_name(const string& id) {
    if(id.empty()||id.find_first_not_of("0123456789")!=string::npos) throw std::invalid_argument("Topic id");
    topic=id;
    base="https://bitcointalk.org/index.php?topic="+topic+".";
    nav="class=\"navPages\" href=\""+base;
}
const char* client = R"(C:\Windows\System32\curl.exe)";

string read_page(const string& path) {
    std::ifstream file(path,std::ios::binary);
    return {std::istreambuf_iterator<char>(file),{}};
}

bool valid(const string& html) {
    return html.find("id=\"subject_")!=string::npos && html.find(base+"msg")!=string::npos
        && html.find("</html>")!=string::npos;
}

int last_offset(const string& html) {
    int last=0;
    for(size_t p=html.find(nav);p!=string::npos;p=html.find(nav,p+nav.size()))
        last=std::max(last,std::stoi(html.substr(p+nav.size())));
    return last;
}

bool request(const string& url, const string& output) {
    static auto next=std::chrono::steady_clock::now();
    std::this_thread::sleep_until(next);
    next=std::chrono::steady_clock::now()+1s;
    return _spawnl(_P_WAIT,client,"curl.exe","--silent","--show-error","--compressed","--max-time","30",
                   "--fail","--output",output.c_str(),url.c_str(),nullptr)==0 && valid(read_page(output));
}

bool fetch(const string& url, const string& output) {
    if(request(url,output)) return true;
    std::this_thread::sleep_for(10s);
    return request(url,output);
}

string page(int offset) {
    auto number=std::to_string(offset), path="cache/"+topic+"."+number+".html";
    if(valid(read_page(path))) return read_page(path);
    if(!fetch(base+number,path+".part")) return {};
    fs::rename(path+".part",path);
    return read_page(path);
}

int record(int offset,const string& data) {
    if(data.empty()) std::cerr << "Unavailable offset " << offset << '\n';
    else std::cout << offset << '\t' << data.size() << std::endl;
    return last_offset(data);
}

void collect() {
    int endpoint=record(0,page(0));
    if(endpoint==0 && !valid(read_page("cache/"+topic+".0.html"))) throw std::runtime_error("Unavailable first page");
    for(int offset=20;offset<=endpoint;offset+=20)
        endpoint=std::max(endpoint,record(offset,page(offset)));
}

int main(int argc,char** argv) try {
    fs::create_directories("cache");
    thread_name(argc==2?argv[1]:"77870");
    collect();
    return 0;
} catch(const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
