#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <process.h>
#include <stdexcept>
#include <string>
#include <thread>
using namespace std::chrono_literals;
namespace fs = std::filesystem;
using std::string;

// Only the public game numbers cited by the operator or the linked player reports.
constexpr int cited_games[] = {946144,982652,2700486,2509466,138258,2355,
    9004289,9006048,9007388,9008061,9010444,9015964,9024356,9029912,9033322,9033321,9033308};

bool get(const string& url, const string& target) {
    static auto next=std::chrono::steady_clock::now();
    std::this_thread::sleep_until(next);
    next=std::chrono::steady_clock::now()+1s;
    return _spawnl(_P_WAIT,R"(C:\Windows\System32\curl.exe)","curl.exe","--silent","--show-error",
        "--compressed","--max-time","30","--fail","--output",target.c_str(),url.c_str(),nullptr)==0;
}

bool valid(const string& file) {
    std::ifstream in(file,std::ios::binary);
    string data{std::istreambuf_iterator<char>(in),{}};
    return data.find("\"depositTxHash\"")!=string::npos && data.find("\"betAmount\"")!=string::npos;
}

bool retrieve(const string& url, const string& target) {
    if(get(url,target) && valid(target)) return true;
    std::this_thread::sleep_for(10s);
    return get(url,target) && valid(target);
}

bool capture(const string& id) {
    string file="cache/game-"+id+".json";
    if(fs::exists(file)) return valid(file);
    if(!retrieve("https://www.satoshidice.com/api/game?id="+id,file+".part")) return false;
    fs::rename(file+".part",file);
    return true;
}

int main() try {
    fs::create_directories("cache");
    for(int id:cited_games) std::cout << id << '\t' << (capture(std::to_string(id))?"cached":"unavailable") << std::endl;
    return 0;
} catch(const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
