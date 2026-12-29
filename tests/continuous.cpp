// SPDX-License-Identifier: MIT
// N4 headless wall-clock experiment. Run via tests/continuous.py.
#include <rove/latest.hpp>
#include <rove/room.hpp>
#include "../src/platform.hpp"
#include "../src/local_wait.hpp"
#include <chrono>
#include <thread>
#include <iostream>
#include <iomanip>

namespace {
using namespace rove;
using namespace rove::room;
using Clock=std::chrono::steady_clock;
using Ns=std::chrono::nanoseconds;
constexpr U end=1950*ms;
using display::Latest;
void check(bool ok) { if (!ok) throw std::logic_error("continuous invariant"); }

void edges() {
    platform::LocalWait unavailable(true,true);
    auto target=Clock::now()+std::chrono::milliseconds(1);
    unavailable.until(target);
    check(Clock::now()>=target && std::string(unavailable.backend())=="fallback");
    Latest a(350,2000), b(350,2000);
    auto frame=wire::encode(wire::Kind::temperature,{1,100,21,.04});
    check(a.pulse(1,&frame) && b.pulse(1,&frame));
    check(a.read([]{return 450;})->sequence==1 && !a.read([]{return 451;}));
    check(!a.read([]{return 445;}) && !a.pulse(2,nullptr));
    check(b.read([]{return 101;})->sequence==1);
    b.revoke();
    check(!b.read([]{return 105;}) && !b.pulse(2,nullptr));
    Latest c(350,800);
    check(c.pulse(1,&frame) && c.pulse(2,nullptr));
    U seen=0,when=0;
    std::optional<Temperature> x;
    check(c.next(seen,when,x,[]{return 460;}) && seen==2 && !x);
    auto recovered=wire::encode(wire::Kind::temperature,{3,500,22,.04});
    check(c.pulse(3,&recovered) && c.read([]{return 501;})->sequence==3);
    check(!c.read([]{return 800;}) && !c.read([]{return 502;}));
    Latest d(350,2000);
    check(d.pulse(1,&frame) && !d.pulse(2,&frame) && !d.read([]{return 102;}));
}

struct Result { U time{},ref{}; double value{}; };
struct Reader {
    std::array<U,20> returned{};
    U resumed{};
    Latest inbox{age,end};
    Session session;
    Stream controls;
    bool linked{}, closed{}, rejected{}, fallback{};
    U sent{}, control{}, masks{}, hints{}, corrections{};
    std::optional<Temperature> last,previous;
    std::array<Result,20> decisions{};
    Result first{},second{};
    explicit Reader(const std::string& mode)
      : session((mode=="floor" || mode=="fallback")?144:cap,
                mode=="velocity" || mode=="floor" || mode=="fallback",mode=="fallback"),
        controls(cap,mode!="hold") {}
    void drain() {
        while (control<session.bytes()) {
            auto e=controls.consume(session.frame(control/72)).value();
            hints+=e.kind==Kind::hint;
            corrections+=e.kind==Kind::correction;
            control+=72;
        }
    }
    void dispatch(const std::string& mode,Temperature x,const wire::Frame& f,bool connected) {
        const U i=x.sequence,t=x.stamp_ns,visible=t+8*ms;
        bool send=false;
        if (mode=="ordinary") send=connected;
        else if (mode=="delta") {
            send=connected && (!linked || !last || visible-last->stamp_ns>age ||
                std::abs(x.celsius-last->celsius)>=tolerance ||
                (previous && std::abs(x.celsius-previous->celsius)>=1));
            if (send) last=x;
            linked=connected;
            if (linked) previous=x;
        } else {
            auto d=connected ? session.observe({0,i,t,t+3*ms,visible,x.celsius})
                             : session.disconnect(visible);
            drain();
            send=d.send;
            if (session.complete() && !closed) {
                closed=true;
                fallback=mode=="fallback" && send;
                rejected=!fallback;
                check(!send || fallback);
            }
            check(!rejected || !send);
        }
        if (send) { ++sent; masks|=U{1}<<i; }
        inbox.pulse(i,send?&f:nullptr);
    }
    void finish(const std::string& mode) {
        inbox.revoke();
        if (mode!="ordinary" && mode!="delta") {
            session.read(end);
            session.cancel();
            drain();
            check(controls.complete());
        }
    }
    void dump() const {
        std::cout<<R"({"control":)"<<control<<R"(,"payload":)"<<sent*48
            <<R"(,"mask":)"<<masks<<R"(,"reject":)"<<rejected<<R"(,"fallback":)"<<fallback
            <<R"(,"hints":)"<<hints<<R"(,"corrections":)"<<corrections
            <<R"(,"probes":[[)"<<first.time<<","<<first.ref<<"],["<<second.time<<","<<second.ref
            <<R"(]],"decisions":[)";
        for (U i=1;i<=19;++i) {
            const auto& r=decisions[i];
            std::cout<<(i==1?"":",")<<"["<<r.time<<","<<r.ref<<","<<r.value<<"]";
        }
        std::cout<<R"(],"resume":)"<<resumed<<R"(,"returned":[)";
        for (U i=1;i<=19;++i) std::cout<<(i==1?"":",")<<returned[i];
        std::cout<<"]}";
    }
};

void trial(const std::string& mode,bool native=false) {
    check(mode=="ordinary" || mode=="delta" || mode=="hold" ||
          mode=="velocity" || mode=="floor" || mode=="fallback");
    auto cpu=platform::cpu_seconds();
    Reader fast(mode),slow(mode);
    InlineRuntime bus;
    auto w=bus.add_node("/room"),r=bus.add_node("/recorder");
    auto topic=bus.advertise(w,"/temperature");
    auto archive=bus.subscribe(r,"/temperature",1,Overflow::reject);
    bus.transition(w,State::active);
    bus.transition(r,State::active);
    std::array<wire::Frame,20> records{};
    platform::LocalWait producer(native);
    const auto start=Clock::now();
    auto now=[&](){return U(std::chrono::duration_cast<Ns>(Clock::now()-start).count());};
    // A timer can wake early. Recheck with the same clock used for scoring.
    auto wait=[&](U t) {
        producer.until(start+Ns(t));
    };
    std::array<U,20> generated{},dispatched{},slow_dispatch{};
    U closing=0;
    auto consume=[&](Reader& reader,bool stall) {
        U seen=0,done=0;
        std::optional<Temperature> x;
        while (reader.inbox.next(seen,done,x,now)) {
            reader.returned[seen]=now();
            reader.decisions[seen]={done,x?x->sequence:0,x?x->celsius:0};
            if (stall && seen==6) {
                while (now()<1160*ms) std::this_thread::sleep_until(start+Ns(1160*ms));
                reader.resumed=now();
            }
        }
    };
    std::thread a(consume,std::ref(fast),false),b(consume,std::ref(slow),true);
    auto probe=[&](U target, Result& out) {
        wait(target);
        U stamp=0;
        auto x=slow.inbox.read([&]{return stamp=now();});
        out={stamp,x?x->sequence:0,0};
    };
    for (U i=1;i<=20;++i) {
        const U t=i*step;
        wait(t);
        generated[i-1]=now();
        Temperature x{i,t,i<=7?20+.125*double(i):23,.04};
        check(bus.publish(topic,x)==rove::Result::accepted);
        const auto actual=bus.take(archive).value();
        auto& f=records[i-1];
        f=wire::encode(wire::Kind::temperature,actual);
        if (i==20) {
            check(!fast.inbox.read(now) && !slow.inbox.read(now));
            break;
        }
        wait(t+8*ms);
        dispatched[i-1]=now();
        fast.dispatch(mode,actual,f,i!=5);
        slow_dispatch[i-1]=now();
        slow.dispatch(mode,actual,f,i!=5 && (i<13 || i>16));
        if (i==11) probe(1160*ms,slow.first);
        if (i==15) probe(1560*ms,slow.second);
        if (i==19) {wait(end);closing=now();fast.finish(mode);slow.finish(mode);}
    }
    a.join();
    b.join();
    auto wall=now();
    auto busy=platform::cpu_seconds()-cpu;
    auto peak=platform::peak_bytes();
    std::cout<<std::setprecision(16)<<R"({"mode":")"<<mode<<R"(","wall_ns":)"<<wall
        <<R"(,"cpu_s":)"<<busy<<R"(,"peak_bytes":)"<<peak<<R"(,"fast":)";
    fast.dump();
    std::cout<<R"(,"slow":)";
    slow.dump();
    std::cout<<R"(,"source":[)";
    for (U j=0;j<20;++j)
        std::cout<<(j?",":"")<<"["<<generated[j]<<","<<dispatched[j]<<"]";
    std::cout<<R"(],"backend":")"<<producer.backend()<<R"(","closing":)"<<closing
             <<R"(,"schedule":[)";
    for (U j=0;j<20;++j)
        std::cout<<(j?",":"")<<"["<<(j+1)*step<<","<<(j==19?0:(j+1)*step+8*ms)
                 <<","<<slow_dispatch[j]<<"]";
    std::cout<<R"(],"archive":")";
    auto hex=[](const auto& frame) {
        for (auto v:frame) std::cout<<std::hex<<std::setfill('0')<<std::setw(2)<<unsigned(v);
    };
    hex(wire::record_header(records.size()));
    for (auto& f:records) hex(f);
    std::cout<<"\"}\n";
}
}
int main(int argc,char** argv) {
    if (argc!=2) return 2;
    if (std::string(argv[1])=="check") edges();
    else if (std::string(argv[1])=="producer-native") trial("ordinary",true);
    else trial(argv[1]);
}
