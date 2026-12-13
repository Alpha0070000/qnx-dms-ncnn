#include "ipc.hpp"
#include <sys/slog2.h>
#include <sys/slogcodes.h>
#include <pthread.h>
#include <sched.h>
#include <memory>
#include <iostream>
#include <signal.h>

static volatile sig_atomic_t stopping=0;
static void stop(int){stopping=1;}
int main(int argc,char** argv){
    name_attach_t* attach=nullptr;slog2_buffer_t buffer=nullptr;
    try{
        std::string name=dms::service_name();int fifo=0;uint64_t idle_ms=30000;
        for(int i=1;i<argc;++i){std::string s=argv[i];
            if(s=="--name"&&i+1<argc)name=argv[++i];
            else if(s=="--fifo"&&i+1<argc)fifo=std::stoi(argv[++i]);
            else if(s=="--idle-ms"&&i+1<argc)idle_ms=std::stoull(argv[++i]);
            else throw std::runtime_error("usage: policy_service [--name name] [--fifo priority] [--idle-ms N]");
        }
        if(idle_ms<100||idle_ms>300000)throw std::runtime_error("idle-ms out of range");
        slog2_buffer_set_config_t logcfg{};logcfg.buffer_set_name="dms_policy";logcfg.num_buffers=1;
        logcfg.verbosity_level=SLOG2_INFO;logcfg.buffer_config[0].buffer_name="lifecycle";logcfg.buffer_config[0].num_pages=4;
        if(slog2_register(&logcfg,&buffer,0)==-1)throw std::runtime_error("slog2_register failed");
        auto log=[&](const char* what){if(slog2f(buffer,0,SLOG2_INFO,"%s",what)==-1)std::cerr<<"slog2 write failed errno="<<errno<<'\n';std::cout<<what<<std::endl;};
        if(fifo){sched_param sp{};sp.sched_priority=fifo;
            int err=pthread_setschedparam(pthread_self(),SCHED_FIFO,&sp);
            if(err)throw std::runtime_error("FIFO request denied errno="+std::to_string(err));
        }
        int policy;sched_param actual{};int err=pthread_getschedparam(pthread_self(),&policy,&actual);
        if(err)throw std::runtime_error("get scheduler failed");
        log(("scheduler policy="+std::to_string(policy)+" assigned_priority="+std::to_string(actual.sched_priority)+" FIFO="+std::to_string(policy==SCHED_FIFO)).c_str());
        // No _NTO_CHF_UNBLOCK: a REPLY timeout must unblock the client even
        // while this service is suspended. Late replies are treated as failure.
        int chid=ChannelCreate(_NTO_CHF_DISCONNECT|_NTO_CHF_COID_DISCONNECT);
        if(chid==-1)throw std::runtime_error("ChannelCreate failed errno="+std::to_string(errno));
        dispatch_t* dispatch=dispatch_create_channel(chid,0);
        if(!dispatch){ChannelDestroy(chid);throw std::runtime_error("dispatch_create_channel failed");}
        attach=name_attach(dispatch,name.c_str(),0);
        if(!attach){dispatch_destroy(dispatch);throw std::runtime_error("name_attach failed errno="+std::to_string(errno));}
        signal(SIGTERM,stop);signal(SIGINT,stop);
        log(("ready service="+name+" pid="+std::to_string(getpid())+" tools=simulated profile=imported idle_ms="+std::to_string(idle_ms)).c_str());
        std::unique_ptr<dms::Policy> engine;uint64_t session=0,seq=0,last_rx=0;int owner=-1;
        auto reset=[&](const char* why){engine.reset();session=seq=last_rx=0;owner=-1;log(why);};
        while(!stopping){
            union Message {dms::Packet packet;_pulse pulse;Message():packet(){} } msg;
            _msg_info info{};uint64_t timeout=100000000;
            if(TimerTimeout(CLOCK_MONOTONIC,_NTO_TIMEOUT_RECEIVE,nullptr,&timeout,nullptr)==-1)throw std::runtime_error("receive timer");
            int rcvid=MsgReceive(attach->chid,&msg,sizeof(msg),&info);
            if(rcvid==-1){
                if(errno==ETIMEDOUT){if(engine&&dms::monotonic_ns()-last_rx>idle_ms*1000000)reset("data_unavailable idle_timeout session_reset");continue;}
                if(errno==EINTR)continue;
                throw std::runtime_error("MsgReceive failed");
            }
            if(rcvid==0){
                if(msg.pulse.code==_PULSE_CODE_DISCONNECT){if(owner==msg.pulse.scoid)reset("data_unavailable producer_disconnect session_reset");ConnectDetach(msg.pulse.scoid);}
                else if(msg.pulse.code==_PULSE_CODE_UNBLOCK)MsgError(msg.pulse.value.sival_int,ETIMEDOUT);
                continue;
            }
            if(msg.packet.type==_IO_CONNECT){MsgReply(rcvid,EOK,nullptr,0);continue;}
            if(msg.packet.type<=_IO_MAX){MsgError(rcvid,ENOSYS);continue;}
            auto reject=[&](int e,const char* why){MsgError(rcvid,e);log(why);};
            _client_info client{};
            if(ConnectClientInfo(info.scoid,&client,0)==-1||client.cred.euid!=geteuid()){
                reject(EACCES,"reject client_uid");continue;
            }
            if(info.srcmsglen!=sizeof(dms::Packet)||msg.packet.type!=dms::message_type||msg.packet.version!=1||msg.packet.bytes!=sizeof(dms::Packet)||msg.packet.reserved){reject(EPROTO,"reject protocol");continue;}
            auto& p=msg.packet;uint64_t now=dms::monotonic_ns();
            if(engine&&now-last_rx>idle_ms*1000000)reset("data_unavailable idle_timeout session_reset");
            if(p.sent_ns>now+100000000||now>p.sent_ns+2000000000ULL){reject(ESTALE,"reject stale_delivery");continue;}
            if(p.op==dms::start){
                if(engine){reject(EBUSY,"reject active_session");continue;}
                if(!p.session||p.sequence){reject(EPROTO,"reject invalid_start");continue;}
                try{engine.reset(new dms::Policy(p.config));}catch(const std::exception&){reject(EINVAL,"reject config");continue;}
                session=p.session;owner=info.scoid;seq=0;last_rx=now;log("session_start warmup_required");
            }else{
                if(!engine||owner!=info.scoid||p.session!=session){reject(ESTALE,"reject session_reset_required");continue;}
                if(p.sequence!=seq+1){reject(EALREADY,"reject sequence");continue;}
                if(p.op!=dms::event&&p.op!=dms::finish){reject(EPROTO,"reject operation");continue;}
            }
            dms::Reply reply;reply.sequence=p.sequence;
            if(p.op==dms::event){
                try{
                    auto r=engine->update(p.frame);auto text=dms::json(r);
                    if(text.size()>=sizeof(reply.json))throw std::runtime_error("reply too large");
                    std::memcpy(reply.json,text.c_str(),text.size()+1);
                    for(const auto& action:r.actions)log(("frame="+std::to_string(r.frame)+" action="+action+" simulated_fixture_actions").c_str());
                }catch(const std::exception&){reject(EINVAL,"reject invalid_frame");continue;}
            }
            seq=p.sequence;last_rx=now;
            if(MsgReply(rcvid,EOK,&reply,sizeof(reply))==-1)reset("data_unavailable reply_failed session_reset");
            else if(p.op==dms::finish)reset("session_finish");
        }
        log("service_stop");name_detach(attach,0);return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';if(buffer)slog2f(buffer,0,SLOG2_ERROR,"service_error %s",e.what());if(attach)name_detach(attach,0);return 1;}
}
