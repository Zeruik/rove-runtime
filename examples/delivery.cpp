// SPDX-License-Identifier: MIT
#include <rove/delivery.hpp>
#include "../src/local_wait.hpp"
#include "../src/platform.hpp"
#include <iostream>

namespace {
using namespace rove;
namespace d = rove::delivery::v1;
using Clock = std::chrono::steady_clock;
using Ns = std::chrono::nanoseconds;
using U = std::uint64_t;
constexpr U ms=1000000;
struct Humidity {
    U sequence, stamp_ns;
    double percent;
    bool valid() const { return sequence && percent>=0 && percent<=100; }
};
struct Stats {
    U live{}, skipped{}, stale{}, history{}, outside{}, spikes{}, bytes{};
    std::vector<U> latency;
    void print() {
        std::sort(latency.begin(),latency.end());
        auto rank=[&](U p){ return live ? latency[(p*live+99)/100-1] : 0; };
        std::cout<<"{\"live\":"<<live<<",\"overwritten\":"<<skipped<<",\"stale\":"<<stale
                 <<",\"history\":"<<history<<",\"outside\":"<<outside<<",\"spikes\":"<<spikes
                 <<",\"bytes\":"<<bytes<<",\"p95_ns\":"<<rank(95)<<",\"p99_ns\":"<<rank(99)<<"}";
    }
};
void require(bool ok) { if(!ok) throw std::runtime_error("delivery invariant"); }

template<class T> class Stream {
    using Bus=TypedRuntime<T,MessageTraits<T>,InlineStorage<T>>;
    using Extension=d::Channel<T,2,8>;
    Bus bus;
    Id topic{},recorder{},readers[2]{};
    std::unique_ptr<Extension> channel;
    typename Extension::Ticket tickets[2];
    std::array<T,60> archive{};
    U stored{},cursor[2]{};
    Stats stats[2];
    const char* name;
    static constexpr U budgets[]={18*ms,45*ms};
    static constexpr U metadata=sizeof(d::Code)+2*sizeof(U);
    bool trace;
    static U elapsed(Clock::time_point start) {
        return static_cast<U>(std::chrono::duration_cast<Ns>(Clock::now()-start).count());
    }
    bool matches(const T& a) const {
        if(!a.sequence || a.sequence>stored) return false;
        const auto& b=archive[a.sequence-1];
        if(a.stamp_ns!=b.stamp_ns) return false;
        if constexpr(std::is_same_v<T,Temperature>)
            return a.celsius==b.celsius && a.variance==b.variance;
        else return a.percent==b.percent;
    }
public:
    Stream(bool extended,const char* label,bool verbose):name(label),trace(verbose) {
        auto writer=bus.add_node("/lab/source"), sink=bus.add_node("/lab/archive");
        topic=bus.advertise(writer,name);
        recorder=bus.subscribe(sink,name,1,Overflow::reject);
        if(extended) channel=std::make_unique<Extension>();
        for(int i=0;i<2;++i) {
            if(channel) {
                tickets[i]=channel->subscribe({1,budgets[i],max_time,i==1,false},0);
                require(bool(tickets[i]));
            } else {
                auto id=bus.add_node(i?"/lab/slow":"/lab/fast");
                readers[i]=bus.subscribe(id,name,1,Overflow::latest);
                bus.transition(id,State::active);
            }
        }
        bus.transition(writer,State::active);
        bus.transition(sink,State::active);
    }
    void emit(U stamp,bool spike,Clock::time_point start) {
        T v{};
        v.sequence=stored+1;
        v.stamp_ns=stamp;
        if constexpr(std::is_same_v<T,Temperature>) v.celsius=21.0+(spike?3:0)+stored%5*0.1;
        else v.percent=45.0+(spike?10:0)+stored%3;
        require(bus.publish(topic,v)==Result::accepted);
        auto item=bus.take(recorder);
        require(item.has_value());
        archive[stored++]=*item;
        require(matches(v));
        if(channel) require(channel->publish(*item,elapsed(start)));
    }
    void poll(int i,Clock::time_point start) {
        if(cursor[i]==stored) return;
        auto& s=stats[i];
        U lost=stored-cursor[i]-1;
        std::optional<T> item;
        if(channel) {
            auto r=channel->read(tickets[i],elapsed(start));
            require(r.skipped==lost && r.sequence==stored &&
                    ((r.code==d::Code::live && r.value) || (r.code==d::Code::stale && !r.value)));
            item=r.value;
            s.bytes+=metadata;
        } else item=bus.take(readers[i]);
        const auto age=elapsed(start)-archive[stored-1].stamp_ns;
        if(item) {
            require(matches(*item) && item->sequence==stored);
            s.bytes+=sizeof(T);
        }
        if(!item || age>budgets[i]) ++s.stale;
        else {
            ++s.live;
            s.latency.push_back(age);
            if(item->stamp_ns==240*ms || item->stamp_ns==780*ms) ++s.spikes;
        }
        s.skipped+=lost;
        if(channel && i) {
            for(auto seq=cursor[i]+1;seq<stored;++seq) {
                auto h=channel->recover(tickets[i],seq,elapsed(start));
                s.bytes+=sizeof(seq)+metadata;
                if(h.code==d::Code::history) {
                    require(h.value && h.value->sequence==seq && matches(*h.value));
                    ++s.history;
                    s.bytes+=sizeof(T);
                } else {
                    require(h.code==d::Code::evicted && !h.value);
                    ++s.outside;
                }
            }
        }
        if(trace && (lost || !item || age>budgets[i]))
            std::cerr<<name<<(i?" slow":" fast")<<" seq="<<stored<<" overwritten="<<lost
                     <<" age_ns="<<age<<(item && age<=budgets[i]?" live":" stale, clear display")
                     <<" cumulative_history="<<s.history<<" outside="<<s.outside<<"\n";
        cursor[i]=stored;
    }
    U total() const { return stored*sizeof(T)*(channel?2:1)+stats[0].bytes+stats[1].bytes; }
    void report() {
        for(auto& s:stats) require(s.live+s.stale+s.skipped==stored);
        std::cout<<"{\"samples\":"<<stored<<",\"archive_B\":"<<stored*sizeof(T)
                 <<",\"handoff_B\":"<<(channel?stored*sizeof(T):0)
                 <<",\"channel_size_B\":"<<(channel?sizeof(Extension):0)<<",\"fast\":";
        stats[0].print();
        std::cout<<",\"slow\":";
        stats[1].print();
        std::cout<<"}";
    }
};
}

int main(int argc,char** argv) try {
    if(argc==2 && std::string(argv[1])=="--version") {
        std::cout<<rove::version<<"\nTechABJ <zeruik@qq.com>\n";
        return 0;
    }
    bool extended=true,trace=false;
    for(int i=1;i<argc;++i) {
        std::string arg=argv[i];
        if(arg=="--ordinary") extended=false;
        else if(arg=="--trace") trace=true;
        else if(arg=="--help") {
            std::cout<<"rove-delivery [--ordinary] [--trace]\n"
                     <<"Synthetic room, delivery v1 by default. --ordinary selects latest-only.\n"
                     <<"--trace explains overwrites, stale values and historical recovery on stderr.\n";
            return 0;
        } else { std::cerr<<"Unknown option. Try --help\n"; return 2; }
    }
    Stream<Temperature> temp(extended,"/lab/temperature",trace);
    Stream<Humidity> rh(extended,"/lab/humidity",trace);
    platform::LocalWait wait(true);
    auto cpu=platform::cpu_seconds();
    auto start=Clock::now();
    for(unsigned tick=0;tick<60;++tick) {
        U stamp=tick*20*ms;
        wait.until(start+Ns(stamp));
        if(tick<28 || tick>30) {
            const bool spike=tick==12 || tick==39;
            temp.emit(stamp,spike,start);
            if(tick%3==0) rh.emit(stamp,spike,start);
        }
        temp.poll(0,start);
        rh.poll(0,start);
        if((tick>=9 && tick<=19)||(tick>=27 && tick<=29)||(tick>=35 && tick<=42)) continue;
        temp.poll(1,start);
        rh.poll(1,start);
    }
    auto duration=std::chrono::duration_cast<Ns>(Clock::now()-start).count();
    cpu=platform::cpu_seconds()-cpu;
    std::cout<<"{\"mode\":\""<<(extended?"v1":"ordinary")<<"\",\"timer\":\""<<wait.backend()
             <<"\",\"elapsed_ns\":"<<duration<<",\"cpu_s\":"<<cpu<<",\"peak_B\":"<<platform::peak_bytes()
             <<",\"total_B\":"<<temp.total()+rh.total()<<",\"temperature\":";
    temp.report();
    std::cout<<",\"humidity\":";
    rh.report();
    std::cout<<"}\n";
    return 0;
} catch(const std::exception& e) { std::cerr<<e.what()<<"\n"; return 1; }
