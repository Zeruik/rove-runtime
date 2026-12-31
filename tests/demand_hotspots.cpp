// SPDX-License-Identifier: MIT
// Diagnostic only: Linux / GNU ld. One thread, 16 independent synthetic sessions
// interleaved per stage. Clocks and materialized outputs differ from demand_trial.
#include <rove/derived_result.hpp>
#include <atomic>
#include <chrono>
#include <iostream>
#include <mutex>
#include <pthread.h>

// Direct call sites in this executable only, not libc internals.
struct Calls { unsigned scalar=0, array=0, lock=0; } calls;
extern "C" void* __real__Znwm(std::size_t);
extern "C" void* __real__Znam(std::size_t);
extern "C" int __real_pthread_mutex_lock(pthread_mutex_t*);
extern "C" void* __wrap__Znwm(std::size_t n) { ++calls.scalar; return __real__Znwm(n); }
extern "C" void* __wrap__Znam(std::size_t n) { ++calls.array; return __real__Znam(n); }
extern "C" int __wrap_pthread_mutex_lock(pthread_mutex_t* m) {
    ++calls.lock;
    return __real_pthread_mutex_lock(m);
}

namespace {
using namespace rove::derived::v1;
using Clock=std::chrono::steady_clock;
constexpr unsigned batch=16, groups=1024;
constexpr Tick ms=1000000;
void require(bool ok) { if (!ok) throw std::logic_error("unexpected diagnostic result"); }
struct Lazy {
    void changed(Tick) {}
    bool superseded(const Record& r,const Sources& live,detail::Counts& n) const {
        for (unsigned i=0;i<live.size();++i) {
            ++n.checks;
            if (r.dependencies[i].sample.sequence!=live[i].sample.sequence) return true;
        }
        return false;
    }
};
enum Phase { empty, construct, update, grant, prior, issue, finish, reuse, at_grant,
             at_expiry, history, index_control, copy_control, phases };
constexpr const char* names[]={"empty","construct","update","grant","prior","issue",
    "finish","reuse","at_grant","at_expiry","history","index_control","copy_control"};
struct Measurements {
    struct Cell { Tick calls=0, ns=0; };
    std::array<Cell,phases> cells{};
    template<typename F> void time(Phase p,F f) {
        const auto before=Clock::now();
        std::atomic_signal_fence(std::memory_order_seq_cst);
        for (unsigned j=0;j<batch;++j) f(j);
        std::atomic_signal_fence(std::memory_order_seq_cst);
        auto elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-before);
        cells[p].ns+=elapsed.count();
        cells[p].calls+=batch;
    }
};
template<class T> using Pack=std::array<T,batch>;
struct Totals {
    Tick changes=0, checks=0, hits=0, calculations=0, checksum=0, history_reads=0;
};

template<class Cache> void run(const char* mode,bool active) {
    Pack<std::optional<Cache>> banks;
    Pack<Permit> a{},b{};
    Pack<Reply> answers{};
    Pack<Version> last{};
    Pack<std::optional<History>> old{};
    Pack<Record> copied{};
    Pack<int> values{};
    Measurements timer;
    Totals total;
    for (unsigned g=0;g<groups+8;++g) {
        if (g==8) { timer={}; total={}; calls={}; }
        const Tick base=(g<8 ? g : g-8)*batch+1;
        timer.time(empty,[](unsigned){});
        timer.time(construct,[&](unsigned j){ banks[j].emplace(base+j); });
        timer.time(update,[&](unsigned j){
            require(banks[j]->ingest(1,{{1,0,21000+int((base+j)%97)},50*ms}));
        });
        for (unsigned w=0;w<4;++w) {
            const Tick t=w*10*ms;
            timer.time(update,[&](unsigned j){
                require(banks[j]->advance(t) && banks[j]->ingest(2,{{w+1,t,22000},t+6*ms}));
            });
            timer.time(grant,[&](unsigned j){
                a[j]=banks[j]->configure(1,Policy{mean(),t+4*ms,false}).value();
                b[j]=banks[j]->configure(2,Policy{mean(),t+9*ms,true}).value();
            });
            if (!active) continue;
            if (w) timer.time(prior,[&](unsigned j){
                old[j]=banks[j]->history(b[j],last[j]);
                require(old[j].value().validity==Status::superseded &&
                        banks[j]->read(b[j],last[j]).status==Status::superseded);
                ++total.history_reads;
            });
            timer.time(issue,[&](unsigned j){
                require(banks[j]->advance(t+ms));
                answers[j]=banks[j]->request(a[j]);
                require(answers[j].status==Status::pending);
            });
            timer.time(finish,[&](unsigned j){
                answers[j]=banks[j]->finish(answers[j].attempt.value());
                const auto& r=answers[j].current.value();
                require(r.id.serial==w+1 && r.id.session==base+j && r.until==t+6*ms &&
                        r.mean_mc==(43000+int((base+j)%97))/2);
                total.checksum+=r.mean_mc;
                last[j]=r.id;
            });
            timer.time(reuse,[&](unsigned j){
                answers[j]=banks[j]->request(b[j]);
                require(answers[j].current.value().id.serial==last[j].serial);
                total.checksum+=answers[j].current->mean_mc;
            });
            timer.time(at_grant,[&](unsigned j){
                require(banks[j]->advance(t+4*ms) &&
                        banks[j]->read(a[j],last[j]).status==Status::expired);
                answers[j]=banks[j]->read(b[j],last[j]);
                require(answers[j].status==Status::valid);
            });
            timer.time(at_expiry,[&](unsigned j){
                require(banks[j]->advance(t+6*ms) &&
                        banks[j]->read(b[j],last[j]).status==Status::expired);
            });
            timer.time(history,[&](unsigned j){
                old[j]=banks[j]->history(b[j],last[j]);
                require(old[j].value().validity==Status::expired && !banks[j]->history(a[j],last[j]));
                ++total.history_reads;
            });
        }
        if (active) {
            // Controls only. Same indexed source, scalar vs whole record written.
            timer.time(index_control,[&](unsigned j){ values[j]=old[j].value().record.mean_mc; });
            __asm__ __volatile__("" : : "m"(values) : "memory");
            timer.time(copy_control,[&](unsigned j){ copied[j]=old[j].value().record; });
            __asm__ __volatile__("" : : "m"(copied) : "memory");
        }
        for (unsigned j=0;j<batch;++j) {
            if (active) require(copied[j].mean_mc==values[j] && copied[j].id.session==base+j);
            const auto c=banks[j]->metrics();
            require(c.changes==5 && c.calculations==(active?4u:0u) && c.hits==c.calculations);
            total.changes+=c.changes;
            total.calculations+=c.calculations;
            total.hits+=c.hits;
            total.checks+=c.checks;
        }
    }
    const Calls measured=calls;
    std::cout<<"{\"mode\":\""<<mode<<"\",\"profile\":\""<<(active?"full-pair":"idle")
             <<"\",\"sessions\":"<<batch*groups<<",\"batch\":"<<batch<<",\"changes\":"<<total.changes
             <<",\"checks\":"<<total.checks<<",\"hits\":"<<total.hits
             <<",\"calculations\":"<<total.calculations<<",\"checksum\":"<<total.checksum
             <<",\"history_reads\":"<<total.history_reads<<",\"record_bytes\":"<<sizeof(Record)
             <<",\"store_bytes\":"<<sizeof(Cache)<<",\"new\":"<<measured.scalar
             <<",\"new_array\":"<<measured.array<<",\"mutex_lock\":"<<measured.lock<<",\"stages\":{";
    for (unsigned i=0;i<phases;++i) {
        if (i) std::cout<<',';
        std::cout<<'"'<<names[i]<<"\":["<<timer.cells[i].calls<<','<<timer.cells[i].ns<<']';
    }
    std::cout<<"}}\n";
}
}

int main() {
    // Calibration before resetting counters. Count linked, direct new, new[] and mutex calls.
    void* scalar=::operator new(16);
    void* array=::operator new[](32);
    std::mutex m;
    m.lock();
    m.unlock();
    ::operator delete(scalar);
    ::operator delete[](array);
    require(calls.scalar && calls.array && calls.lock);
    for (bool active:{false,true}) {
        run<detail::Bank<Lazy>>("lazy",active);
        run<Store>("prefix",active);
    }
}
