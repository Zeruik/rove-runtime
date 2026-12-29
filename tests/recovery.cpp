// SPDX-License-Identifier: MIT
// N6 finite, in-process synthetic fixture. No external device or network.
#include <rove/latest.hpp>
#include <rove/recovery.hpp>
#include "../src/platform.hpp"
#include "../src/local_wait.hpp"
#include <iostream>
#include <iomanip>
#include <type_traits>
#include <thread>

namespace {
using namespace rove;
using namespace rove::recovery::v1;
using Clock=std::chrono::steady_clock;
using Ns=std::chrono::nanoseconds;
constexpr U ms=1000000,step=100*ms,age=350*ms,until=1950*ms;
using A=display::Latest;
using B=rove::recovery::v1::Inbox<Policy::backlog>;
using D=rove::recovery::v1::Inbox<Policy::demand>;
using C=rove::recovery::v1::Inbox<Policy::changes>;
void check(bool ok) { if (!ok) throw std::logic_error("recovery invariant"); }

template<class Block> void hex(const Block& block) {
    for (auto b:block) std::cout<<std::hex<<std::setfill('0')<<std::setw(2)<<unsigned(b);
    std::cout<<std::dec;
}

// Storage for measurement instrumentation, separate from the tested mailbox.
struct Row {
    U sampled{},returned{};
    std::optional<Temperature> current;
    std::optional<Receipt> receipt;
    std::array<wire::Frame,3> history{};
    std::size_t count{};
    void dump() const {
        std::cout<<"["<<sampled<<","<<returned<<","<<(current?current->sequence:0)
                 <<","<<(current?current->celsius:0)<<",[";
        if (receipt) {
            const auto& r=*receipt;
            std::cout<<r.route.session<<","<<r.route.reader<<","<<r.route.generation<<","
                     <<r.tick<<","<<r.flags<<","<<r.first_skip<<","<<r.last_skip<<","
                     <<r.first_gap<<","<<r.last_gap<<","<<r.gaps<<","<<r.changes<<","
                     <<r.evicted<<","<<r.lost_pairs;
        }
        std::cout<<"],[";
        for (std::size_t i=0;i<count;i++) {
            if (i) std::cout<<",";
            std::cout<<'"'; hex(history[i]); std::cout<<'"';
        }
        std::cout<<"]]";
    }
};

template<class Box> struct Reader {
    static constexpr bool plain=std::is_same_v<Box,A>;
    const Route route;
    static Box make(Route id) {
        if constexpr (plain) return A(age,until);
        else return Box({id,until,age,20*ms,true});
    }
    Box box;
    std::array<Row,20> rows{};
    struct Fetch {
        U begin{},finish{};
        Reply status{};
        std::array<wire::Frame,2> pair{};
    };
    std::array<Fetch,20> fetches{};
    U wake{},payload{};
    explicit Reader(U id):route{1,id,1},box(make(route)) {}
    void pulse(U i,const wire::Frame* f) {
        if constexpr (plain) check(box.pulse(i,f));
        else check(box.pulse(route,i,i*step,f));
        if (f) payload+=f->size();
    }
    template<class Now> bool take(U& i,Now now) {
        if constexpr (plain) {
            U stamp=0;
            std::optional<Temperature> x;
            if (!box.next(i,stamp,x,now)) return false;
            auto returned=now();
            auto& r=rows[i];
            r.returned=returned; r.sampled=stamp; r.current=x;
        } else {
            typename Box::Delivery d;
            if (!box.next(route,d,now)) return false;
            auto returned=now();
            i=d.tick;
            auto& r=rows[i];
            r.returned=returned; r.sampled=d.sampled; r.current=d.current;
            if constexpr (std::is_same_v<Box,D>) {
                check(!d.count);
                if (d.notice && (d.notice->flags & skipped) && (d.notice->flags & changed)) {
                    auto& f=fetches[i];
                    f.begin=now();
                    f.status=box.request({route,d.notice->tick},f.pair,now);
                    f.finish=now();
                }
            }
            r.receipt=d.notice; r.count=d.count;
            for (std::size_t j=0;j<d.count;j++) r.history[j]=d.history[j];
        }
        return true;
    }
    void dump() {
        std::size_t depth=0,peak=0;
        if constexpr (!plain) { depth=Box::capacity; peak=box.peak(); }
        std::cout<<R"({"object":)"<<sizeof(Box)<<R"(,"history_slots":)"<<depth
                 <<R"(,"peak_history":)"<<peak<<R"(,"resume":)"<<wake
                 <<R"(,"payload":)"<<payload<<R"(,"reads":[)";
        for (U i=1;i<=19;i++) {
            if (i!=1) std::cout<<",";
            rows[i].dump();
        }
        std::cout<<R"(],"fetches":[)";
        bool comma=false;
        for (U i=1;i<=19;++i) {
            const auto& f=fetches[i];
            if (!f.begin) continue;
            if (comma) std::cout<<",";
            comma=true;
            std::cout<<"["<<i<<","<<f.begin<<","<<f.finish<<","<<U(f.status);
            if (f.status==Reply::ok) {
                for (auto& frame:f.pair) { std::cout<<",\""; hex(frame); std::cout<<'"'; }
            } else check(f.pair==std::array<wire::Frame,2>{});
            std::cout<<"]";
        }
        std::cout<<"]}";
    }
};

template<class Box> void trial(char policy) {
    const auto cpu=platform::cpu_seconds();
    Reader<Box> fast(1),slow(2);
    InlineRuntime bus;
    auto w=bus.add_node("/room"),r=bus.add_node("/recorder");
    auto topic=bus.advertise(w,"/temperature");
    auto archive=bus.subscribe(r,"/temperature",1,Overflow::reject);
    bus.transition(w,State::active);
    bus.transition(r,State::active);
    platform::LocalWait producer(true);
    std::array<wire::Frame,20> records{};
    std::array<U,20> made{},first{},second{};
    auto start=Clock::now();
    auto now=[&](){return U(std::chrono::duration_cast<Ns>(Clock::now()-start).count());};
    auto wait=[&](U t){producer.until(start+Ns(t));};
    auto run=[&](Reader<Box>& reader,bool pause) {
        U i=0;
        while (reader.take(i,now)) {
            if (pause && i==6) {
                while (now()<1160*ms) std::this_thread::sleep_until(start+Ns(1160*ms));
                reader.wake=now();
            }
        }
    };
    std::thread a(run,std::ref(fast),false),b(run,std::ref(slow),true);
    U closed=0;
    for (U i=1;i<=20;i++) {
        auto t=i*step;
        wait(t);
        made[i-1]=now();
        Temperature x{i,t,i<=7?20+.125*double(i):23,.04};
        check(bus.publish(topic,x)==Result::accepted);
        auto& frame=records[i-1];
        frame=wire::encode(wire::Kind::temperature,bus.take(archive).value());
        if (i==20) break;
        wait(t+8*ms);
        first[i-1]=now();
        fast.pulse(i,i!=5?&frame:nullptr);
        second[i-1]=now();
        slow.pulse(i,i!=5 && (i<13 || i>16)?&frame:nullptr);
        if (i==19) {
            wait(until);
            closed=now();
            fast.box.revoke();
            slow.box.revoke();
        }
    }
    a.join(); b.join();
    static_assert(sizeof(Request)==32 && sizeof(Reply)==8);
    U last=19;
    check(!fast.take(last,now) && !slow.take(last,now));
    auto wall=now();
    auto busy=platform::cpu_seconds()-cpu;
    auto peak=platform::peak_bytes();
    std::cout<<std::setprecision(16)<<R"({"policy":")"<<policy<<R"(","timer":")"
             <<producer.backend()<<R"(","cpu_s":)"<<busy<<R"(,"wall_ns":)"<<wall
             <<R"(,"peak_bytes":)"<<peak<<R"(,"closed":)"<<closed
             <<R"(,"receipt_size":)"<<sizeof(Receipt)<<R"(,"fast":)";
    fast.dump(); std::cout<<R"(,"slow":)"; slow.dump();
    std::cout<<R"(,"source":[)";
    for (U i=0;i<20;++i)
        std::cout<<(i?",":"")<<"["<<made[i]<<","<<first[i]<<","<<second[i]<<"]";
    std::cout<<R"(],"archive":")";
    hex(wire::record_header(20));
    for (auto& f:records) hex(f);
    std::cout<<"\"}\n";
}
}
int main(int argc,char** argv) {
    if (argc!=2 || std::string(argv[1]).size()!=1) return 2;
    switch(argv[1][0]) {
        case 'A': trial<A>('A'); break;
        case 'B': trial<B>('B'); break;
        case 'D': trial<D>('D'); break;
        case 'C': trial<C>('C'); break;
        default:return 2;
    }
}
