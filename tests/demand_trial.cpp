// SPDX-License-Identifier: MIT
// Fixed, opt-in store trial. No devices, transport or real-time scheduling.
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif
#include <rove/derived_result.hpp>
#include <algorithm>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using namespace rove::derived::v1;
using Clock = std::chrono::steady_clock;
constexpr Tick ms = 1000000;
constexpr unsigned sessions = 65536;
void need(bool ok, const char* what) {
    if (!ok) throw std::runtime_error(what);
}
Tick elapsed(Clock::time_point start) {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
}
#ifdef _WIN32
Tick cpu_ns() {
    FILETIME creation, exit, kernel, user;
    need(GetProcessTimes(GetCurrentProcess(),&creation,&exit,&kernel,&user),"process times");
    auto ticks=[](FILETIME t) { return (Tick{t.dwHighDateTime}<<32) + t.dwLowDateTime; };
    return (ticks(kernel)+ticks(user))*100;
}
Tick peak_bytes() {
    PROCESS_MEMORY_COUNTERS m{};
    need(GetProcessMemoryInfo(GetCurrentProcess(),&m,sizeof(m)),"working set");
    return m.PeakWorkingSetSize;
}
#else
rusage usage() {
    rusage r{};
    need(getrusage(RUSAGE_SELF,&r)==0,"rusage");
    return r;
}
Tick cpu_ns() {
    auto r=usage();
    auto ns=[](timeval t) { return static_cast<Tick>(t.tv_sec)*1000000000+t.tv_usec*1000; };
    return ns(r.ru_utime)+ns(r.ru_stime);
}
Tick peak_bytes() { return static_cast<Tick>(usage().ru_maxrss)*1024; } // Linux
#endif

// Same API, history, lazy sharing, reader checks and capacity. Compare both
// versions on use instead of advancing a superseded prefix on ingest.
struct Lazy {
    void changed(Tick) {}
    bool superseded(const Record& old,const Sources& live,detail::Counts& n) const {
        for (unsigned i=0; i<live.size(); ++i) {
            ++n.checks;
            if (old.dependencies[i].sample.sequence!=live[i].sample.sequence) return true;
        }
        return false;
    }
};
struct Load { const char* name; unsigned windows, readers; };
constexpr Load loads[]={{"idle",0,0},{"sparse",1,1},{"sparse-pair",1,2},
                        {"full",4,1},{"full-pair",4,2}};
struct Totals {
    unsigned requests=0, calculations=0, hits=0, checks=0, superseded=0, expired=0, history=0;
    Tick checksum=0;
};

template<class Cache>
void trace(Tick session,Load load,Totals& totals,std::vector<Tick>& latency) {
    Cache bank(session);
    const int left=21000+int(session%97);
    const int expected=(left+22000)/2;
    need(bank.ingest(1,{{1,0,left},50*ms}),"left");
    Version prior{};
    for (unsigned i=0;i<4;++i) {
        const Tick t=i*10*ms;
        need(bank.advance(t) && bank.ingest(2,{{1+i,t,22000},t+6*ms}),"right");
        auto a=bank.configure(1,Policy{mean(),t+4*ms,false}).value();
        auto b=bank.configure(2,Policy{mean(),t+9*ms,true}).value();
        if (prior.serial) {
            auto old=bank.history(b,prior).value();
            auto stale=bank.read(b,prior);
            need(stale.status==Status::superseded && !stale.current &&
                 old.validity==Status::superseded && old.record.mean_mc==expected &&
                 old.record.dependencies[1].sample.sequence==i,"prior version");
            ++totals.superseded;
        }
        if (i<4-load.windows) continue;
        need(bank.advance(t+ms),"issue");
        for (unsigned reader=0;reader<load.readers;++reader) {
            auto start=Clock::now();
            auto reply=bank.request(reader ? b : a);
            if (reply.attempt) reply=bank.finish(*reply.attempt);
            const Tick ns=elapsed(start);
            const auto& r=reply.current.value();
            need(reply.status==Status::valid && r.id.session==session &&
                 r.id.serial==i+load.windows-3 && r.produced==t+ms &&
                 r.dependencies[1].sample.sequence==1+i && r.until==t+6*ms &&
                 r.mean_mc==expected,"requested result");
            latency.at(totals.requests++)=ns;
            totals.checksum+=r.mean_mc;
            prior=r.id;
        }
        need(bank.advance(t+4*ms),"grant boundary");
        auto stopped=bank.read(a,prior);
        auto live=bank.read(b,prior);
        need(stopped.status==Status::expired && !stopped.current &&
             live.status==Status::valid && live.current.value().mean_mc==expected,"grant");
        need(bank.advance(t+6*ms),"input boundary");
        auto stale=bank.read(b,prior);
        auto archive=bank.history(b,prior).value();
        need(stale.status==Status::expired && !stale.current &&
             archive.validity==Status::expired && archive.record.mean_mc==expected &&
             !bank.history(a,prior),"history");
        totals.expired+=2;
        ++totals.history;
    }
    auto n=bank.metrics();
    need(n.changes==5 && n.calculations==load.windows && bank.retained()==load.windows &&
         n.hits==(load.readers==2 ? load.windows : 0),"session totals");
    totals.calculations+=n.calculations;
    totals.hits+=n.hits;
    totals.checks+=n.checks;
}

template<class Cache>
void measure(const std::string& mode,Load load) {
    std::vector<Tick> latency(8*sessions);
    // Touch the full allocation even on the no-demand path.
    volatile Tick* touch=latency.data();
    for (unsigned i=0;i<latency.size();i+=256) touch[i]=0;
    Totals warm{}, total{};
    for (unsigned i=1;i<=128;++i) trace<Cache>(i,load,warm,latency);
    const auto before=cpu_ns();
    auto start=Clock::now();
    for (unsigned i=1;i<=sessions;++i) trace<Cache>(i,load,total,latency);
    auto wall=elapsed(start);
    auto cpu=cpu_ns()-before;
    auto peak=peak_bytes();
    need(total.requests==sessions*load.windows*load.readers,"requests");
    std::sort(latency.begin(),latency.begin()+total.requests);
    auto p=[&](unsigned percentile) {
        return total.requests ? std::to_string(latency[(percentile*total.requests+99)/100-1]) :
                               std::string("null");
    };
    std::cout<<"{\"mode\":\""<<mode<<"\",\"profile\":\""<<load.name<<"\",\"sessions\":"<<sessions
             <<",\"requests\":"<<total.requests<<",\"calculations\":"<<total.calculations
             <<",\"hits\":"<<total.hits<<",\"checks\":"<<total.checks<<",\"expired\":"<<total.expired
             <<",\"history_at_expiry\":"<<total.history<<",\"superseded\":"<<total.superseded
             <<",\"checksum\":"<<total.checksum<<",\"wall_ns\":"<<wall<<",\"cpu_ns\":"<<cpu
             <<",\"peak_bytes\":"<<peak<<",\"store_bytes\":"<<sizeof(Cache)
             <<",\"p50_ns\":"<<p(50)<<",\"p95_ns\":"<<p(95)<<",\"p99_ns\":"<<p(99)<<"}\n";
}
} // namespace

int main(int argc,char** argv) try {
    if (argc!=3) return 2;
    const std::string mode=argv[1];
    for (auto load:loads) if (load.name==std::string(argv[2])) {
        if (mode=="prefix") measure<Store>(mode,load);
        else if (mode=="lazy") measure<detail::Bank<Lazy>>(mode,load);
        else return 2;
        return 0;
    }
    return 2;
} catch (const std::exception& e) {
    std::cerr<<"trial stopped at "<<e.what()<<"\n";
    return 1;
}
