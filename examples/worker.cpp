// SPDX-License-Identifier: MIT
#include <rove/worker.hpp>
#include "../src/local_wait.hpp"
#include "../src/platform.hpp"
#include <atomic>
#include <iostream>

namespace {
using namespace rove;
namespace d=rove::delivery::v1;
using U=d::Time;
using Clock=std::chrono::steady_clock;
using Ns=std::chrono::nanoseconds;
constexpr U ms=1000000, lead=40*ms, step=20*ms;
constexpr U status=sizeof(d::Code)+2*sizeof(U);
struct Humidity {
    U sequence,stamp_ns;
    double percent;
    bool valid() const { return sequence && percent>=0 && percent<=100; }
};
void check(bool ok) { if(!ok) throw std::logic_error("worker invariant"); }
bool paused(unsigned k) {
    return (k>=9 && k<=19)||(k>=27 && k<=29)||(k>=35 && k<=42);
}
struct Reader {
    U stale{},spikes{},bytes{},last{},lost{};
    std::vector<U> ages;
    void report(U n) {
        std::sort(ages.begin(),ages.end());
        auto p=[&](U rank){return ages.empty()?0:ages[(rank*ages.size()+99)/100-1];};
        check(n>=last && ages.size()+stale+lost==last);
        std::cout<<"{\"live\":"<<ages.size()<<",\"stale\":"<<stale<<",\"gaps\":"<<lost
                 <<",\"tail\":"<<n-last<<",\"spikes\":"<<spikes<<",\"bytes\":"<<bytes
                 <<",\"p95_ns\":"<<p(95)<<",\"p99_ns\":"<<p(99)<<"}";
    }
};
struct Request {
    U seq;
    const char* result;
    U capture,arrival;
    bool fallback;
};

template<class T> class TopicRun {
    using Box=d::WorkerInbox<T,8,4>;
    using Bus=TypedRuntime<T,MessageTraits<T>,InlineStorage<T>>;
    Bus bus;
    Id topic{},recorder{},fast{},slow{};
    std::unique_ptr<Box> box;
    const Clock::time_point start;
    std::array<T,60> archive{};
    U n{},busy{},history_bytes{};
    Reader normal,worker;
    std::vector<Request> log;
    U now() const { return std::chrono::duration_cast<Ns>(Clock::now()-start).count(); }
    static bool same(T a,T b) {
        if(a.sequence!=b.sequence || a.stamp_ns!=b.stamp_ns) return false;
        if constexpr(std::is_same_v<T,Temperature>)
            return a.celsius==b.celsius && a.variance==b.variance;
        else return a.percent==b.percent;
    }
    void receive(Reader& r,U seq,std::optional<T> item,U age,U budget) {
        check(seq>r.last && seq<=archive.size());
        if(item) {
            check(same(*item,archive[seq-1]));
            r.bytes+=sizeof(T);
        }
        if(item && age<=budget) {
            r.ages.push_back(age);
            auto stamp=item->stamp_ns-lead;
            if(stamp==12*step || stamp==39*step) ++r.spikes;
        } else ++r.stale;
        r.lost+=seq-r.last-1;
        r.last=seq;
    }
public:
    TopicRun(Clock::time_point epoch,bool ordinary,const char* label):start(epoch) {
        auto source=bus.add_node("/lab/source");
        auto sink=bus.add_node("/lab/recorder");
        auto quick=bus.add_node("/lab/fast");
        topic=bus.advertise(source,label);
        recorder=bus.subscribe(sink,label,1,Overflow::reject);
        fast=bus.subscribe(quick,label,1,Overflow::latest);
        if(ordinary) {
            auto id=bus.add_node("/lab/slow");
            slow=bus.subscribe(id,label,1,Overflow::latest);
            bus.transition(id,State::active);
        } else box=std::make_unique<Box>(d::Grant{1,45*ms,max_time,true,false},epoch);
        for(auto id:{source,sink,quick}) bus.transition(id,State::active);
    }
    void emit(unsigned k) {
        T v{};
        v.sequence=n+1;
        v.stamp_ns=lead+k*step;
        const bool spike=k==12 || k==39;
        if constexpr(std::is_same_v<T,Temperature>) v.celsius=21+(spike?3:0)+n%5*0.1;
        else v.percent=45+(spike?10:0)+n%3;
        check(bus.publish(topic,v)==Result::accepted);
        auto a=bus.take(recorder);
        check(a && same(*a,v));
        archive[n++]=*a;
        auto f=bus.take(fast);
        check(bool(f));
        receive(normal,n,f,now()-v.stamp_ns,18*ms);
        if(box) {
            auto outcome=box->offer(*a);
            if(outcome==d::Offer::busy) ++busy;
            else check(outcome==d::Offer::accepted);
        }
    }
    void baseline() {
        if(auto item=bus.take(slow))
            receive(worker,item->sequence,item,now()-item->stamp_ns,45*ms);
    }
    // The accepted offer publishes prior immutable archive cells via the inbox mutex.
    // Only the test oracle reads them. No fallback reads from the recorder.
    void poll(unsigned uptake,unsigned& ordinal) {
        auto r=box->read();
        if(r.code==d::Code::empty) return;
        const auto arrived=now();
        check((r.code==d::Code::live && r.value) || (r.code==d::Code::stale && !r.value));
        const auto first=worker.last+1;
        worker.bytes+=status;
        receive(worker,r.sequence,r.value,arrived-archive.at(r.sequence-1).stamp_ns,45*ms);
        for(U q=first;q<r.sequence;++q) {
            bool select=uptake==100 || (uptake==50 && ordinal%2==0);
            ++ordinal;
            if(!select) continue;
            auto h=box->recover(q);
            const U end=now();
            const char* result="history";
            history_bytes+=sizeof(q)+status;
            if(h.code==d::Code::history) {
                check(h.value && same(*h.value,archive.at(q-1)));
                history_bytes+=sizeof(T);
            } else {
                check(!h.value);
                if(h.code==d::Code::limited) result="limited";
                else if(h.code==d::Code::evicted) result="evicted";
                else if(h.code==d::Code::missing) result="missing";
                else throw std::logic_error("unexpected history result");
            }
            bool fallback=!h.value && r.value && box->fresh(r.sequence);
            log.push_back({q,result,archive[q-1].stamp_ns,end,fallback});
        }
    }
    U handoff() const { return box?n*(sizeof(T)+sizeof(d::Offer)):0; }
    U total() const { return n*sizeof(T)+handoff()+worker.bytes+normal.bytes+history_bytes; }
    void report(U expected) {
        check(n==expected);
        std::cout<<"{\"samples\":"<<n<<",\"archive_B\":"<<n*sizeof(T)<<",\"handoff_B\":"<<handoff()
                 <<",\"inbox_B\":"<<(box?sizeof(Box):0)<<",\"busy\":"<<busy<<",\"fast\":";
        normal.report(n);
        std::cout<<",\"slow\":";
        worker.report(n);
        std::cout<<",\"history_B\":"<<history_bytes<<",\"requests\":[";
        bool comma=false;
        for(auto& r:log) {
            if(comma) std::cout<<",";
            comma=true;
            std::cout<<"["<<r.seq<<",\""<<r.result<<"\","<<r.capture<<","<<r.arrival<<","<<r.fallback<<"]";
        }
        std::cout<<"]}";
    }
};
}

int main(int argc,char** argv) try {
    std::string mode=argc==2?argv[1]:"";
    if(mode=="--help" || (mode!="ordinary" && mode!="0" && mode!="50" && mode!="100")) {
        std::cout<<"rove-worker ordinary|0|50|100\nSynthetic room. Select ordinary or history request percentage.\n";
        return mode=="--help"?0:2;
    }
    const bool ordinary=mode=="ordinary";
    const unsigned uptake=mode=="100"?100:mode=="50"?50:0;
    auto origin=Clock::now();
    TopicRun<Temperature> temp(origin,ordinary,"/lab/temperature");
    TopicRun<Humidity> rh(origin,ordinary,"/lab/humidity");
    platform::LocalWait timer(true);
    std::atomic<unsigned> tick{0};
    std::atomic<bool> stop{false};
    std::exception_ptr failure;
    std::thread consumer;
    auto cpu=platform::cpu_seconds();
    if(!ordinary) consumer=std::thread([&] {
        try {
            platform::LocalWait wake(true);
            unsigned seen=0,ordinal=0;
            while(!stop.load()) {
                unsigned current=tick.load();
                if(current==seen) {
                    wake.until(Clock::now()+Ns(ms));
                    continue;
                }
                seen=current;
                if(!paused(current-1)) {
                    temp.poll(uptake,ordinal);
                    rh.poll(uptake,ordinal);
                }
                if(current==60) break;
            }
        } catch(...) { failure=std::current_exception(); }
    });
    try {
        for(unsigned k=0;k<60;++k) {
            timer.until(origin+Ns(lead+k*step));
            if(k<28 || k>30) {
                temp.emit(k);
                if(k%3==0) rh.emit(k);
            }
            if(ordinary && !paused(k)) {
                temp.baseline();
                rh.baseline();
            }
            tick.store(k+1);
        }
    } catch(...) {
        stop.store(true);
        if(consumer.joinable()) consumer.join();
        throw;
    }
    if(consumer.joinable()) consumer.join();
    if(failure) std::rethrow_exception(failure);
    cpu=platform::cpu_seconds()-cpu;
    auto elapsed=std::chrono::duration_cast<Ns>(Clock::now()-origin).count();
    std::cout<<"{\"mode\":\""<<mode<<"\",\"total_B\":"<<temp.total()+rh.total()
             <<",\"elapsed_ns\":"<<elapsed<<",\"cpu_s\":"<<cpu<<",\"peak_B\":"<<platform::peak_bytes()
             <<",\"temperature\":";
    temp.report(57);
    std::cout<<",\"humidity\":";
    rh.report(19);
    std::cout<<"}\n";
    return 0;
} catch(const std::exception& e) { std::cerr<<e.what()<<"\n"; return 1; }
