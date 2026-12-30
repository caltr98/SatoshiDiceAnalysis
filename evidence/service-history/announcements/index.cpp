#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <sstream>
#include <utility>
#include <string>
#include <stdexcept>
#include <array>
#include <vector>

using std::string;
namespace fs = std::filesystem;
constexpr size_t end_text=string::npos;
const string anchor="<a name=\"msg";
const string post_start="<div class=\"post\">";
const string domain="https://bitcointalk.org/index.php?topic=";
string topic;

// ISO-8859-1 HTML uses the Windows-1252 mapping in browsers, including smart quotation marks.
string utf8(const std::wstring& text) {
    int n=static_cast<int>(text.size());
    int bytes=WideCharToMultiByte(CP_UTF8,0,text.data(),n,nullptr,0,nullptr,nullptr);
    string out(bytes,0);
    WideCharToMultiByte(CP_UTF8,0,text.data(),n,out.data(),bytes,nullptr,nullptr);
    return out;
}

string read(const fs::path& path) {
    std::ifstream file(path,std::ios::binary);
    string data{std::istreambuf_iterator<char>(file),{}};
    std::wstring wide(data.size(),0);
    wide.resize(MultiByteToWideChar(1252,0,data.data(),static_cast<int>(data.size()),wide.data(),static_cast<int>(wide.size())));
    return utf8(wide);
}

string part(const string& s, const string& start, const string& end) {
    auto begin=s.find(start);
    if(begin==end_text) return {};
    begin+=start.size();
    return s.substr(begin,s.find(end,begin)-begin);
}

void replace_all(string& s,const string& needle,const string& sub) {
    for(auto at=s.find(needle);at!=end_text;at=s.find(needle,at+sub.size()))
        s.replace(at,needle.size(),sub);
}

string decode(string s) {
    constexpr std::pair<const char*,const char*> replacements[] = {
        {"&nbsp;"," "},{"&#039;","'"},{"&lt;","<"},{"&gt;",">"},{"&quot;","\""},{"&amp;","&"}};
    for(auto [code,value]:replacements) replace_all(s,code,value);
    for(char& c:s) if(c=='\r'||c=='\n'||c=='\t') c=' ';
    return s;
}

struct Body {
    string text, links;
    int depth=1, suppressed=0;
    void start_div(const string& tag) {
        ++depth;
        if(!suppressed && (tag.find("class=\"quote")!=end_text || tag.find("class=\"altquote")!=end_text))
            suppressed=depth;
    }
    void end_div() {
        if(suppressed==depth) suppressed=0;
        --depth;
        if(!suppressed) text+=' ';
    }
    void mark(const string& tag) {
        if(tag.find("<div")==0) start_div(tag);
        if(tag=="</div>") end_div();
        if(!suppressed && tag.find("<br")==0) text+=' ';
        if(!suppressed && tag.find("<a ")==0) links+=part(tag,"href=\"","\"")+" ";
    }
    void character(const string& html,size_t& pos) {
        if(!suppressed) text+=html[pos];
        ++pos;
    }
    void token(const string& html,size_t& pos) {
        if(html[pos]!='<') return character(html,pos);
        auto close=html.find('>',pos);
        if(close==end_text) throw std::runtime_error("Incomplete tag");
        mark(html.substr(pos,close-pos+1));
        pos=close+1;
    }
    explicit Body(const string& raw) {
        auto pos=raw.find(post_start);
        if(pos==end_text) throw std::runtime_error("Missing post");
        for(pos+=post_start.size();pos<raw.size() && depth>0;) token(raw,pos);
        if(depth!=0) throw std::runtime_error("Incomplete post");
    }
};

string when(const string& block) {
    auto line=part(block.substr(block.find("id=\"subject_")),"<div class=\"smalltext\">","</div>");
    if(line.find("<span")==0) return part(line,">","</span>");
    return line.substr(0,line.find("<"));
}

string author(const string& block) {
    auto a=part(block,"title=\"View the profile of ","\"");
    if(!a.empty()) return a;
    return part(part(block,"class=\"poster_info\"","<div class=\"smalltext\">"),"<b>","</b>");
}

struct Page {
    std::ostream& index;
    std::set<string> seen;
    void row(const string& block,int offset) {
        auto id=part(block,anchor,"\"");
        if(id.empty()||!seen.insert(id).second) throw std::runtime_error("Duplicate or missing ID "+id);
        Body body(block);
        metadata(block,id,offset);
        index<<decode(body.text)<<'\t'<<decode(body.links)<<'\n';
    }
    void metadata(const string& block,const string& id,int offset) {
        index<<offset<<'\t'<<part(block,"id=\"ignmsgbttns","\"")<<'\t'<<id<<'\t';
        index<<part(block,"action=profile;u=","\"")<<'\t'<<decode(author(block))<<'\t';
        index<<when(block)<<'\t'<<part(block,"title=\"Last edit: ","\"")<<'\t';
        index<<domain<<topic<<".msg"<<id<<"#msg"<<id<<'\t';
    }
    void scan(const string& page,int offset) {
        for(auto pos=page.find(anchor);pos!=end_text;) {
            auto next=page.find(anchor,pos+anchor.size());
            row(page.substr(pos,next-pos),offset);
            pos=next;
        }
    }
};

int offset_of(const fs::path& path) {
    return std::stoi(part(path.filename().string(),topic+".",".html"));
}
std::vector<int> available() {
    std::vector<int> offsets;
    for(const auto& item:fs::directory_iterator("cache"))
        if(item.path().extension()==".html" && item.path().stem().string().find(topic+".")==0)
            offsets.push_back(offset_of(item.path()));
    std::sort(offsets.begin(),offsets.end());
    return offsets;
}

void parse(std::ostream& file) {
    Page page{file,{}};
    file<<"page_offset\tpost_no\tmsg\tuid\tauthor\tposted\tedited\turl\tbody\tlinks\n";
    for(auto offset:available()) page.scan(read("cache/"+topic+"."+std::to_string(offset)+".html"),offset);
    std::cout<<page.seen.size()<<" distinct posts\n";
}

void save(const string& path,const string& data) {
    std::ofstream file(path,std::ios::binary);
    file << data;
    file.close();
    if(!file) throw std::runtime_error("Cannot write index");
}

void write_or_verify(const string& path,const string& data) {
    if(!fs::exists(path)) return save(path,data);
    std::ifstream previous(path,std::ios::binary);
    string saved{std::istreambuf_iterator<char>(previous),{}};
    if(saved!=data) throw std::runtime_error("Cached index differs from sources: "+path);
    std::cout << "Verified " << path << '\n';
}

void index_topic() {
    std::ostringstream data;
    parse(data);
    write_or_verify(topic=="77870"?"cache/index.tsv":"cache/"+topic+".tsv",data.str());
}

int main(int argc,char** argv) try {
    topic=argc==2?argv[1]:"77870";
    if(topic.empty()||topic.find_first_not_of("0123456789")!=string::npos) throw std::invalid_argument("Topic id");
    index_topic();
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
