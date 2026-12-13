#include "input.hpp"
#include <iostream>
int main(int argc,char** argv){
    try{
        if(argc!=3)throw std::runtime_error("usage: policy_replay input.tsv output.jsonl");
        dms::distinct_output(argv[1],argv[2]);
        std::ifstream in(argv[1]);std::ofstream out(argv[2]);
        if(!in||!out)throw std::runtime_error("file open failed");
        dms::Policy policy(dms::read_config(in));dms::Frame f;size_t count=0;
        while(dms::read_frame(in,f)){out<<dms::json(policy.update(f))<<'\n';++count;}
        if(!count)throw std::runtime_error("no frames");
        out.flush();if(!out)throw std::runtime_error("write failed");
        std::cout<<"policy frames="<<count<<" normal_exit=0 tools=simulated profile=imported\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
