#include "ipc.hpp"
#include <sys/wait.h>
#include <signal.h>
#include <limits>
#include <iostream>

static void require(bool ok,const char* name){if(!ok)throw std::runtime_error(name);std::cout<<"PASS "<<name<<std::endl;}
static void rejected(int coid,dms::Packet p,int expected,const char* name){
    p.sent_ns=dms::monotonic_ns();dms::Reply r;int result=dms::send_packet(coid,p,r);
    require(result==-1&&errno==expected,name);
}
int main(int argc,char** argv){
    pid_t child=-1;int coid=-1;
    try{
        if(argc!=2)throw std::runtime_error("usage: policy_fault_test service-executable");
        std::string name="dms-test-"+std::to_string(getpid());
        child=fork();if(child==-1)throw std::runtime_error("fork");
        if(child==0){execl(argv[1],argv[1],"--name",name.c_str(),"--idle-ms","200","--fifo","11",static_cast<char*>(nullptr));_exit(127);}
        for(int i=0;i<200&&coid==-1;++i){usleep(10000);coid=name_open(name.c_str(),0);}
        require(coid!=-1,"service_start_and_name_open");
        dms::Packet p;dms::Reply r;p.session=dms::monotonic_ns();p.op=dms::start;
        dms::checked_send(coid,p,r);require(true,"start_session");
        auto bad=p;bad.version=99;rejected(coid,bad,EPROTO,"reject_version");
        bad=p;bad.bytes=1;rejected(coid,bad,EPROTO,"reject_declared_size");
        bad=p;bad.sent_ns=dms::monotonic_ns();uint64_t timeout=1000000000;
        TimerTimeout(CLOCK_MONOTONIC,_NTO_TIMEOUT_SEND|_NTO_TIMEOUT_REPLY,nullptr,&timeout,nullptr);
        int status=MsgSend(coid,&bad,sizeof(bad)-1,&r,sizeof(r));require(status==-1&&errno==EPROTO,"reject_short_packet");
        int peer=name_open(name.c_str(),0);require(peer!=-1,"second_client_connect");
        rejected(peer,p,EBUSY,"reject_competing_start");
        bad=p;bad.op=dms::event;bad.sequence=1;++bad.session;
        rejected(peer,bad,ESTALE,"reject_wrong_session");name_close(peer);
        pid_t stranger=fork();if(stranger==-1)throw std::runtime_error("fork peer");
        if(stranger==0){int c=name_open(name.c_str(),0);dms::Packet b=p;b.op=dms::event;b.sequence=1;b.sent_ns=dms::monotonic_ns();dms::Reply response;int result=dms::send_packet(c,b,response);int e=errno;name_close(c);_exit(result==-1&&e==ESTALE?0:1);}
        int peer_status=0;waitpid(stranger,&peer_status,0);require(WIFEXITED(peer_status)&&WEXITSTATUS(peer_status)==0,"reject_other_process_event");
        p.op=dms::event;p.sequence=1;p.frame={0,0,0.,1.,0};dms::checked_send(coid,p,r);
        require(std::string(r.json).find("\"frame\":0")!=std::string::npos,"first_event");
        rejected(coid,p,EALREADY,"reject_duplicate_sequence");
        p.sequence=2;rejected(coid,p,EINVAL,"reject_nonmonotonic_frame");
        p.frame.index=1;p.frame.ts=.2;p.frame.move=std::numeric_limits<double>::quiet_NaN();
        rejected(coid,p,EINVAL,"reject_nonfinite_frame");p.frame.move=1;
        p.sent_ns=dms::monotonic_ns()-3000000000ULL;status=dms::send_packet(coid,p,r);
        require(status==-1&&errno==ESTALE,"reject_stale_delivery");
        dms::checked_send(coid,p,r);require(true,"valid_after_rejected_frames");
        usleep(500000);p.sequence=3;p.frame.index=2;p.frame.ts=.4;
        rejected(coid,p,ESTALE,"idle_expires_session");
        p.op=dms::start;p.sequence=0;++p.session;dms::checked_send(coid,p,r);
        name_close(coid);coid=-1;
        usleep(50000);coid=name_open(name.c_str(),0);require(coid!=-1,"reconnect_after_disconnect");
        ++p.session;dms::checked_send(coid,p,r);require(true,"restart_warmup_after_disconnect");
        kill(child,SIGSTOP);usleep(20000);p.op=dms::event;p.sequence=1;p.frame={0,0,0.,1.,0};p.sent_ns=dms::monotonic_ns();
        uint64_t before=dms::monotonic_ns();status=dms::send_packet(coid,p,r,100000000);
        int saved=errno;double elapsed=(dms::monotonic_ns()-before)/1e6;
        require(status==-1&&saved==ETIMEDOUT,"suspended_service_SEND_timeout");
        std::cout<<"timeout_elapsed_ms="<<elapsed<<" environment=QNX_QEMU_TCG_no_deadline_claim"<<std::endl;
        kill(child,SIGKILL);waitpid(child,nullptr,0);child=-1;
        p.sent_ns=dms::monotonic_ns();status=dms::send_packet(coid,p,r);saved=errno;
        require(status==-1&&(saved==ESRCH||saved==EBADF),"server_death_detected");
        std::cout<<"server_death_errno="<<saved<<std::endl;name_close(coid);coid=-1;
        child=fork();if(child==-1)throw std::runtime_error("fork restart");
        if(child==0){execl(argv[1],argv[1],"--name",name.c_str(),"--idle-ms","200","--fifo","11",static_cast<char*>(nullptr));_exit(127);}
        for(int i=0;i<200&&coid==-1;++i){usleep(10000);coid=name_open(name.c_str(),0);}
        require(coid!=-1,"service_restart_same_name");
        p=dms::Packet{};p.session=dms::monotonic_ns();p.op=dms::start;dms::checked_send(coid,p,r);
        p.op=dms::event;p.sequence=1;p.frame={0,0,0.,1.,0};dms::checked_send(coid,p,r);
        require(std::string(r.json).find("null,0,0,0,0,")!=std::string::npos,"service_restart_clears_warmup");
        p.op=dms::finish;p.sequence=2;dms::checked_send(coid,p,r);name_close(coid);coid=-1;
        kill(child,SIGTERM);waitpid(child,nullptr,0);child=-1;
        // Isolated RECEIVED-but-not-replied test, same channel flags as service.
        int pipefd[2];if(pipe(pipefd))throw std::runtime_error("pipe");
        child=fork();if(child==-1)throw std::runtime_error("fork timeout test");
        if(child==0){close(pipefd[0]);int ch=ChannelCreate(_NTO_CHF_DISCONNECT|_NTO_CHF_COID_DISCONNECT);write(pipefd[1],&ch,sizeof(ch));dms::Packet m;int id=MsgReceive(ch,&m,sizeof(m),nullptr);usleep(500000);if(id>0)MsgReply(id,EOK,nullptr,0);ChannelDestroy(ch);_exit(0);}
        close(pipefd[1]);int ch=-1;ssize_t n=read(pipefd[0],&ch,sizeof(ch));close(pipefd[0]);require(n==sizeof(ch)&&ch!=-1,"reply_timeout_channel");
        coid=ConnectAttach(0,child,ch,_NTO_SIDE_CHANNEL,0);require(coid!=-1,"reply_timeout_connect");
        p.sent_ns=dms::monotonic_ns();status=dms::send_packet(coid,p,r,100000000);
        require(status==-1&&errno==ETIMEDOUT,"received_request_REPLY_timeout");
        ConnectDetach(coid);coid=-1;waitpid(child,nullptr,0);child=-1;
        std::cout<<"fault_checks_complete normal_exit=0 synthetic_protocol_tests_only\n";return 0;
    }catch(const std::exception& e){if(child>0){kill(child,SIGCONT);kill(child,SIGKILL);waitpid(child,nullptr,0);}if(coid!=-1)name_close(coid);std::cerr<<"FAIL "<<e.what()<<" errno="<<errno<<'\n';return 1;}
}
