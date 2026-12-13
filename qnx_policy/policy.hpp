#pragma once
// Frozen Python policy semantics, independent of perception/model code.
// Context and tools below are simulated, as in the reference replay.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace dms {
constexpr double eps=1e-9;
inline double clip(double x){return std::min(1.,std::max(0.,x));}
struct Config {
    double baseline=149.835, blink=13.9518, night_advance=59.636,
        hot_advance=12.8356, city_advance=-55.9169, hot_above=26.,
        cabin=27., driven=100., reply_at=6., blink_window=30.;
    int32_t night=1, city=0;
    void validate() const {
        const double values[]={baseline,blink,night_advance,hot_advance,city_advance,hot_above,cabin,driven,reply_at,blink_window};
        for(double x:values)if(!std::isfinite(x))throw std::runtime_error("nonfinite config");
        if(blink<=0||blink_window<=0||blink_window>300||driven<0||reply_at<0||
           (night!=0&&night!=1)||(city!=0&&city!=1))throw std::runtime_error("invalid config");
        for(int mask=0;mask<8;++mask){
            double advance=0;
            if(mask&1)advance+=night_advance;
            if(mask&2)advance+=hot_advance;
            if(mask&4)advance+=city_advance;
            if(!std::isfinite(advance)||!std::isfinite(baseline-advance))
                throw std::runtime_error("overflowing profile effects");
        }
    }
};
// eye: 0=open, 1=closed, 2=unknown. Negative move encodes unavailable.
struct Frame {int64_t index=0, blinks=0; double ts=0, move=-1; int32_t eye=2;};
struct Observation { Frame f; double dt; int64_t inc; };
struct Result {
    int64_t frame=0; double ts=0,onset=0,context=0,bpm=-1,deviation=0,
        closure=0,trend=0,decline=0,precursor=0,risk=0,closed_s=0,open_s=0;
    std::string before,after; std::vector<std::string> actions;
};
class Policy {
    Config cfg; std::deque<Observation> rows; Frame prev; bool have_prev=false;
    double closed_s=0,open_s=0,cabin,cool_at=-1,hold_until=-1,deferred=-1,episode_peak=0;
    bool preventive=false,first_severe=false,reply_sent=false;
    std::string level="monitoring";
public:
    explicit Policy(const Config& c):cfg(c),cabin(c.cabin){cfg.validate();}
    Result update(const Frame& f){
        if(!std::isfinite(f.ts)||!std::isfinite(f.move)||f.ts<0||f.index<0||f.blinks<0||f.eye<0||f.eye>2)
            throw std::runtime_error("invalid frame");
        if(have_prev&&(f.index<=prev.index||f.ts<=prev.ts||f.blinks<prev.blinks))
            throw std::runtime_error("out of sequence");
        if(rows.size()>=10000&&f.ts-rows.front().f.ts<cfg.blink_window)
            throw std::runtime_error("observation capacity exceeded");
        Result r; r.frame=f.index;r.ts=f.ts;r.before=level;
        auto action=[&](const char* s){r.actions.push_back(s);};
        if(cool_at>=0&&f.ts+eps>=cool_at){cabin=25.;cool_at=-1;action("cooling");}
        double dt=have_prev?f.ts-prev.ts:0;
        if(dt>.5){rows.clear();closed_s=open_s=0;dt=0;}
        closed_s=f.eye==1?closed_s+dt:0;open_s=f.eye==0?open_s+dt:0;
        int64_t inc=have_prev&&dt!=0?f.blinks-prev.blinks:0;
        prev=f;have_prev=true;rows.push_back({f,dt,inc});
        double cutoff=f.ts-cfg.blink_window;
        while(!rows.empty()&&rows.front().f.ts<=cutoff+eps)rows.pop_front();
        double valid=0;int64_t blinks=0;int rn=0,pn=0,rc=0,pc=0,rmn=0,pmn=0;
        double rm=0,pm=0,boundary=f.ts-1.2;
        for(const auto& o:rows){
            if(o.f.eye!=2){valid+=std::min(o.dt,o.f.ts-cutoff);blinks+=o.inc;}
            bool recent=o.f.ts>boundary+eps;
            bool prior=o.f.ts>boundary-1.2+eps&&o.f.ts<=boundary+eps;
            if(recent){if(o.f.eye!=2){++rn;rc+=o.f.eye==1;}if(o.f.move>=0){rm+=o.f.move;++rmn;}}
            if(prior){if(o.f.eye!=2){++pn;pc+=o.f.eye==1;}if(o.f.move>=0){pm+=o.f.move;++pmn;}}
        }
        if(valid+eps>=cfg.blink_window){r.bpm=blinks*60./valid;r.deviation=clip(std::abs(r.bpm-cfg.blink)/cfg.blink);}
        r.closure=rn?double(rc)/rn:0;
        if(rn&&pn)r.trend=clip((r.closure-double(pc)/pn)/.5);
        if(rmn&&pmn&&pm/pmn>0)r.decline=clip(1-(rm/rmn)/(pm/pmn));
        // R=100(.55C+.25B+.15E+.05M), precursor excludes E and M.
        // Match Python baseline - sum(active advances), including its order.
        double advance=0;
        if(cfg.night)advance+=cfg.night_advance;
        if(cabin>cfg.hot_above)advance+=cfg.hot_advance;
        if(cfg.city)advance+=cfg.city_advance;
        r.onset=cfg.baseline-advance;
        r.context=clip(.5+(cfg.driven+f.ts/60-r.onset)/60);
        r.precursor=100*(.55*r.context+.25*r.deviation);
        r.risk=r.precursor+100*(.15*r.trend+.05*r.decline);
        r.closed_s=closed_s;r.open_s=open_s;
        bool severe=closed_s+eps>=.4;
        if(severe&&!first_severe){first_severe=true;action("first_severe");}
        if(level=="monitoring"&&!preventive&&r.precursor>=65&&!severe){
            preventive=true;level="preventive";action("preventive");action("voice_reminder");
            action("rest_stop_lookup");action("cabin_precool");cool_at=f.ts+2;
        }
        if(level=="preventive"&&!reply_sent&&f.ts+eps>=cfg.reply_at){
            reply_sent=true;hold_until=f.ts+1;action("driver_reply");
        }
        if(level!="monitoring")episode_peak=std::max(episode_peak,r.closure);
        if(severe&&level!="strong"){
            bool skip=false;
            if(hold_until>=0&&f.ts<hold_until-eps){
                if(deferred<0){deferred=closed_s;action("deferred");skip=true;}
                else if(closed_s<=deferred+eps)skip=true;
                else action("resume");
            }
            if(!skip){level="strong";action("strong_warning");episode_peak=std::max(episode_peak,r.closure);hold_until=deferred=-1;}
        } else if(!severe){
            deferred=-1;
            if(level!="monitoring"&&open_s+eps>=.8&&r.closure<episode_peak){
                level="monitoring";episode_peak=0;hold_until=-1;action("recovery");
            }
        }
        r.after=level;return r;
    }
};
inline std::string json(const Result& r){
    std::ostringstream o;o<<std::setprecision(17)<<"{\"frame\":"<<r.frame<<",\"timestamp_s\":"<<r.ts;
    o<<",\"features\":["<<r.onset<<','<<r.context<<',';
    if(r.bpm<0)o<<"null";else o<<r.bpm;
    o<<','<<r.deviation<<','<<r.closure<<','<<r.trend<<','<<r.decline<<','<<r.precursor<<','<<r.risk<<','<<r.closed_s<<','<<r.open_s<<']';
    o<<",\"before\":\""<<r.before<<"\",\"after\":\""<<r.after<<"\",\"actions\":[";
    for(size_t i=0;i<r.actions.size();++i){if(i)o<<',';o<<'"'<<r.actions[i]<<'"';}
    o<<"]}";return o.str();
}
}
