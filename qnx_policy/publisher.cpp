#include "input.hpp"
#include "ipc.hpp"
#include "json_frame.hpp"
#include <iostream>
int main(int argc,char** argv){
    int coid=-1;
    try{
        bool json_mode=argc>1&&std::string(argv[1])=="--json";
        int offset=json_mode?2:0;
        if(argc<3+offset||argc>4+offset)throw std::runtime_error("usage: policy_publish input.tsv output.jsonl [service-name] OR policy_publish --json config.tsv events.jsonl output.jsonl [service-name]");
        dms::distinct_output(json_mode?argv[2]:argv[1],argv[2+offset]);
        if(json_mode)dms::distinct_output(argv[3],argv[2+offset]);
        std::ifstream config_file(json_mode?argv[2]:argv[1]);
        if(!config_file)throw std::runtime_error("config open failed");
        auto config=dms::read_config(config_file);
        std::ifstream json_input;if(json_mode){json_input.open(argv[3]);if(!json_input)throw std::runtime_error("JSON open failed");}
        std::istream& in=json_mode?json_input:config_file;
        std::ofstream out(argv[2+offset]);if(!out)throw std::runtime_error("output open failed");
        std::string name=argc==4+offset?argv[3+offset]:dms::service_name();
        coid=name_open(name.c_str(),0);if(coid==-1)throw std::runtime_error("service unavailable errno="+std::to_string(errno));
        dms::Packet p;dms::Reply reply;p.op=dms::start;p.session=dms::monotonic_ns();p.config=config;
        dms::checked_send(coid,p,reply);dms::Frame f;size_t count=0;
        while(json_mode?dms::read_json_frame(in,f):dms::read_frame(in,f)){p.op=dms::event;p.frame=f;++p.sequence;dms::checked_send(coid,p,reply);out<<reply.json<<'\n';++count;}
        if(!count)throw std::runtime_error("no frames, monitoring unavailable");
        p.op=dms::finish;++p.sequence;dms::checked_send(coid,p,reply);
        name_close(coid);coid=-1;out.flush();if(!out)throw std::runtime_error("write failed");
        std::cout<<"native IPC frames="<<count<<" normal_exit=0 policy_runs_in=QNX_service tools=simulated\n";return 0;
    }catch(const std::exception& e){if(coid!=-1)name_close(coid);std::cerr<<e.what()<<'\n';return 1;}
}
