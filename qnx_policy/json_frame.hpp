#pragma once
// Small strict reader for the ASCII JSON emitted by the existing perception
// executable. It validates the whole object, including unknown array fields.
#include "policy.hpp"
#include <map>
#include <cctype>
#include <cstdlib>
#include <istream>
namespace dms {
struct Value {
    enum Kind {null_value,number,string,object,array,boolean} kind=null_value;
    double numeric=0;std::string text;std::map<std::string,Value> fields;
};
class JsonReader {
    const std::string& s;size_t pos=0;
    [[noreturn]] void fail(){throw std::runtime_error("invalid perception JSON");}
    void space(){while(pos<s.size()&&(s[pos]==' '||s[pos]=='\r'||s[pos]=='\n'||s[pos]=='\t'))++pos;}
    bool take(char c){space();if(pos<s.size()&&s[pos]==c){++pos;return true;}return false;}
    std::string text(){
        if(!take('"'))fail();
        std::string result;
        while(pos<s.size()){
            unsigned char c=s[pos++];if(c=='"')return result;if(c<32||c>=128)fail();
            if(c=='\\'){
                if(pos==s.size())fail();
                c=s[pos++];
                switch(c){case '"':case '\\':case '/':result+=char(c);break;
                case 'n':result+='\n';break;case 'r':result+='\r';break;case 't':result+='\t';break;
                case 'b':result+='\b';break;case 'f':result+='\f';break;default:fail();}
            }else result+=char(c);
        }fail();
    }
    Value value(int depth){
        if(depth>16)fail();
        space();if(pos==s.size())fail();Value v;
        if(s[pos]=='"'){v.kind=Value::string;v.text=text();return v;}
        if(take('{')){
            v.kind=Value::object;if(take('}'))return v;
            do{auto key=text();if(!take(':'))fail();auto item=value(depth+1);if(!v.fields.emplace(key,std::move(item)).second)fail();}while(take(','));
            if(!take('}'))fail();
            return v;
        }
        if(take('[')){v.kind=Value::array;if(take(']'))return v;do{value(depth+1);}while(take(','));if(!take(']'))fail();return v;}
        for(const auto& literal:{std::string("null"),std::string("true"),std::string("false")}){
            if(s.compare(pos,literal.size(),literal)==0){pos+=literal.size();v.kind=literal=="null"?Value::null_value:Value::boolean;return v;}
        }
        size_t begin=pos;if(s[pos]=='-')++pos;
        if(pos==s.size()||!std::isdigit(static_cast<unsigned char>(s[pos])))fail();
        if(s[pos]=='0')++pos;else while(pos<s.size()&&std::isdigit(static_cast<unsigned char>(s[pos])))++pos;
        if(pos<s.size()&&s[pos]=='.'){++pos;size_t start=pos;while(pos<s.size()&&std::isdigit(static_cast<unsigned char>(s[pos])))++pos;if(pos==start)fail();}
        if(pos<s.size()&&(s[pos]=='e'||s[pos]=='E')){++pos;if(pos<s.size()&&(s[pos]=='+'||s[pos]=='-'))++pos;size_t start=pos;while(pos<s.size()&&std::isdigit(static_cast<unsigned char>(s[pos])))++pos;if(pos==start)fail();}
        char* end=nullptr;std::string token=s.substr(begin,pos-begin);v.numeric=std::strtod(token.c_str(),&end);
        if(!end||*end||!std::isfinite(v.numeric))fail();
        v.kind=Value::number;return v;
    }
public:
    explicit JsonReader(const std::string& source):s(source){}
    Value parse(){Value v=value(0);space();if(pos!=s.size()||v.kind!=Value::object)fail();return v;}
};
inline Frame json_frame(const std::string& line){
    auto root=JsonReader(line).parse();
    auto field=[&](const char* name)->const Value&{auto it=root.fields.find(name);if(it==root.fields.end())throw std::runtime_error("missing perception field");return it->second;};
    auto number=[&](const char* name){const auto& v=field(name);if(v.kind!=Value::number)throw std::runtime_error("invalid numeric field");return v.numeric;};
    auto integer=[&](const char* name){double x=number(name);if(x<0||x>9007199254740991.||std::floor(x)!=x)throw std::runtime_error("invalid integer field");return int64_t(x);};
    Frame f;f.index=integer("frame");f.blinks=integer("blink_count");f.ts=number("timestamp_s");
    const auto& eye=field("eye_state");if(eye.kind!=Value::string)throw std::runtime_error("invalid eye state");
    if(eye.text=="open")f.eye=0;else if(eye.text=="closed")f.eye=1;else if(eye.text=="unknown")f.eye=2;else throw std::runtime_error("unknown eye state");
    const auto& move=field("head_move");if(move.kind==Value::null_value)f.move=-1;
    else {f.move=number("head_move");if(f.move<0)throw std::runtime_error("negative motion");}
    if(f.ts<0)throw std::runtime_error("negative timestamp");
    return f;
}
inline bool read_json_frame(std::istream& in,Frame& f){
    std::string line;char ch=0;
    while(in.get(ch)){if(ch=='\n')break;if(line.size()>=65536)throw std::runtime_error("JSON line too long");line+=ch;}
    if(line.empty()&&in.eof())return false;
    if(!in&& !in.eof())throw std::runtime_error("JSON read error");
    f=json_frame(line);return true;
}
}
