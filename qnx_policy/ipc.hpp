#pragma once
#include "policy.hpp"
#include <sys/neutrino.h>
#include <sys/dispatch.h>
#include <sys/iomsg.h>
#include <time.h>
#include <cerrno>
#include <cstring>
#include <unistd.h>
namespace dms {
constexpr uint16_t message_type=_IO_MAX+77;
enum Op : uint32_t {start=1,event=2,finish=3};
// Local x86_64/QNX wire ABI only. Both ends use the same header/compiler.
// No pointers, std::string, or process-owned handles cross this boundary.
struct Packet {
    uint16_t type=message_type,version=1;
    uint32_t bytes=sizeof(Packet),op=0,reserved=0;
    uint64_t session=0,sequence=0,sent_ns=0;
    Config config{};Frame frame{};
};
struct Reply {uint32_t version=1,bytes=sizeof(Reply);uint64_t sequence=0;char json[2048]{};};
inline uint64_t monotonic_ns(){timespec t{};if(clock_gettime(CLOCK_MONOTONIC,&t))throw std::runtime_error("clock_gettime");return uint64_t(t.tv_sec)*1000000000+uint64_t(t.tv_nsec);}
inline std::string service_name(){return "dms-policy-"+std::to_string(getuid());}
inline int send_packet(int coid,const Packet& p,Reply& r,uint64_t timeout_ns=2000000000ULL){
    if(TimerTimeout(CLOCK_MONOTONIC,_NTO_TIMEOUT_SEND|_NTO_TIMEOUT_REPLY,nullptr,&timeout_ns,nullptr)==-1)return -1;
    return MsgSend(coid,&p,sizeof(p),&r,sizeof(r));
}
inline void checked_send(int coid,Packet& p,Reply& r){
    p.sent_ns=monotonic_ns();
    if(send_packet(coid,p,r)==-1)throw std::runtime_error("IPC failed, monitoring unavailable; errno="+std::to_string(errno));
    if(r.version!=1||r.bytes!=sizeof(r)||r.sequence!=p.sequence||!std::memchr(r.json,0,sizeof(r.json)))throw std::runtime_error("invalid reply");
}
}
