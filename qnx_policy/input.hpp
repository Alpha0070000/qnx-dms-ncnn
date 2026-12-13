#pragma once
#include "policy.hpp"
#include <fstream>
#include <cstring>
#include <cctype>
#include <filesystem>
namespace dms {
// Bit-exact IEEE754 tokens avoid target libc decimal-parser rounding at
// strict Python boundaries such as dt > 0.5. This is not a policy epsilon change.
inline double read_real(std::istream& in){
    std::string s;if(!(in>>s)||s.size()!=17||s[0]!='d')throw std::runtime_error("invalid binary64 token");
    for(size_t i=1;i<s.size();++i)if(!std::isxdigit(static_cast<unsigned char>(s[i])))throw std::runtime_error("invalid binary64 digits");
    size_t end=0;uint64_t bits=std::stoull(s.substr(1),&end,16);
    if(end!=16)throw std::runtime_error("invalid binary64 digits");
    double value;static_assert(sizeof(value)==sizeof(bits),"binary64 required");
    std::memcpy(&value,&bits,sizeof(value));return value;
}
inline Config read_config(std::istream& in){
    Config c;std::string magic;
    if(!(in>>magic)||magic!="DMS_POLICY_V1")throw std::runtime_error("invalid config header");
    c.baseline=read_real(in);c.blink=read_real(in);c.night_advance=read_real(in);c.hot_advance=read_real(in);
    c.city_advance=read_real(in);c.hot_above=read_real(in);c.cabin=read_real(in);c.driven=read_real(in);
    if(!(in>>c.night>>c.city))throw std::runtime_error("invalid context flags");
    c.reply_at=read_real(in);c.blink_window=read_real(in);
    c.validate();return c;
}
inline bool read_frame(std::istream& in,Frame& f){
    in>>std::ws;
    if(in.eof())return false;
    if(!(in>>f.index))throw std::runtime_error("invalid frame index");
    f.ts=read_real(in);
    if(!(in>>f.eye>>f.blinks))throw std::runtime_error("invalid frame fields");
    f.move=read_real(in);
    return true;
}
inline void distinct_output(const char* input,const char* output){
    std::error_code error;
    if(std::filesystem::equivalent(input,output,error))
        throw std::runtime_error("output aliases input");
}
}
