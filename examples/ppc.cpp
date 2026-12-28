// SPDX-License-Identifier: MIT
#include <rove/assisted.hpp>
#include "../src/platform.hpp"
#include <chrono>
#include <iostream>
#include <iomanip>
using namespace rove;
using namespace rove::preview;
using Clock = std::chrono::steady_clock;
constexpr Ns ms=1000000, step=100*ms;
void check(bool ok) { if (!ok) throw std::logic_error("ppc_invariant"); }

template<class T> struct Pipe {
    TypedRuntime<T> graph;
    Id topic,reader;
    explicit Pipe(const char* name) {
        auto a=graph.add_node("/lab/source"), b=graph.add_node("/lab/display");
        topic=graph.advertise(a,name);
        reader=graph.subscribe(b,name,1,Overflow::reject);
        graph.transition(a,State::active);
        graph.transition(b,State::active);
    }
    T pass(const T& x) {
        check(graph.publish(topic,x)==Result::accepted);
        auto y=graph.take(reader);
        check(bool(y));
        return *y;
    }
};
VisibleObservation observation(Ns i,double c) { return {{i,i*step,c,0.01},i*step+5*ms}; }
void counterexample() {
    Dashboard d(Strategy::velocity);
    auto seed=[&]() {
        check(d.receive(d.session(),observation(1,20)).accepted);
        auto p=d.receive(d.session(),observation(2,21)).issued;
        check(p && p->estimate_c==22 && d.deliver(*p,299*ms));
        return *p;
    };
    auto old=seed();
    check(!d.view(300*ms).hint && d.view(300*ms,true).hint_visible_ns==299*ms);
    auto c=d.receive(1,observation(3,20));
    check(c.correction && c.correction->hint_visible_ns==299*ms && c.correction->residual_c==-2 &&
          d.view(305*ms,true).observed->sample.celsius==20 && !d.view(305*ms,true).hint);
    check(!d.view(300*ms,true).observed && d.view(305*ms).observed.has_value());
    d.reset(); seed();
    check(!d.deliver(old,300*ms) && !d.receive(1,observation(3,25)).accepted);
    d.cancel();
    check(!d.view(300*ms,true).hint && !d.receive(2,observation(3,20)).issued);
    d.reset(); seed();
    check(!d.view(345*ms,true).hint && !d.view(300*ms,true).hint);
    d.reset(); seed();
    check(!d.view(290*ms,true).hint && !d.view(300*ms,true).hint);
    d.reset(); seed();
    auto duplicate=observation(2,99);
    duplicate.visible_ns=300*ms;
    check(!d.receive(d.session(),duplicate).accepted && !d.view(300*ms,true).hint &&
          d.view(300*ms).observed->sample.celsius==21);
    d.reset(); seed();
    auto late=observation(3,19);
    late.visible_ns=410*ms;
    auto result=d.receive(d.session(),late);
    check(result.accepted && !result.correction && !result.issued &&
          d.view(410*ms,true).observed->sample.celsius==19);
    d.reset();
    check(!d.view(0,true).observed);
    d.receive(d.session(),observation(1,20));
    auto hint=d.receive(d.session(),observation(2,21)).issued;
    auto altered=hint.value();
    altered.estimate_c=23;
    check(!d.deliver(altered,299*ms) && !d.view(300*ms,true).hint);
    check(hint && !d.deliver(*hint,301*ms) && !d.view(301*ms,true).hint);
    d.reset();
    d.receive(d.session(),observation(1,20));
    check(d.receive(d.session(),observation(2,21)).issued.has_value());
    check(!d.receive(d.session(),observation(3,19)).correction);
    d.reset(); seed();
    auto reordered=observation(1,19);
    reordered.visible_ns=300*ms;
    check(!d.receive(d.session(),reordered).accepted && !d.view(300*ms,true).hint &&
          d.view(300*ms).observed->sample.sequence==2);
    d.reset();
    d.receive(d.session(),observation(1,20));
    auto jitter=observation(2,20);
    ++jitter.sample.stamp_ns;
    check(!d.receive(d.session(),jitter).issued);
    check(!d.receive(d.session(),observation(3,21)).issued);
    check(d.receive(d.session(),observation(4,21)).issued.has_value());
    auto gap=d.receive(d.session(),observation(7,20));
    check(gap.accepted && !gap.correction && !gap.issued);
    check(d.receive(d.session(),observation(8,20)).issued.has_value());
    Dashboard ordinary;
    ordinary.receive(1,observation(1,20));
    check(!ordinary.receive(1,observation(2,21)).issued && !ordinary.view(300*ms,true).hint);
}
int main(int argc,char** argv) {
    if (argc==2 && std::string(argv[1])=="check") { counterexample(); return 0; }
    const std::map<std::string,Strategy> choices{{"observations",Strategy::observations},
        {"persistence",Strategy::persistence},{"velocity",Strategy::velocity},{"guarded",Strategy::guarded}};
    std::string name=argc==2 ? argv[1] : "observations";
    if (argc>2 || !choices.count(name)) return 2;
    Dashboard d(choices.at(name));
    Pipe<Temperature> actual("/lab/observed");
    Pipe<Hint> hints("/lab/hints");
    const Ns count=200000;
    std::vector<Ns> latency;
    latency.reserve(count);
    Ns timely=0, issued=0, corrected=0;
    double absolute=0, assisted=0, checksum=0;
    const auto cpu=platform::cpu_seconds();
    const auto begin=Clock::now();
    for (Ns i=1;i<=count;++i) {
        const auto phase=i%12;
        const auto x=observation(i,20+double(phase<=6 ? phase : 12-phase)/4);
        auto start=Clock::now();
        auto received=actual.pass(x.sample);
        auto delivery=d.receive(1,{received,x.visible_ns});
        check(delivery.accepted);
        if (delivery.correction) ++corrected;
        if (delivery.issued) {
            ++issued;
            auto h=hints.pass(*delivery.issued);
            d.deliver(h,h.stamp_ns+(i%5==0 ? 1 : 0));
        }
        const auto target=(i+1)*step;
        auto frame=d.view(target+(i%5==0 ? 1 : 0),true);
        check(frame.observed && frame.observed->sample.sequence==i);
        const double displayed=frame.hint ? frame.hint->estimate_c : frame.observed->sample.celsius;
        latency.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count());
        checksum+=received.celsius;
        // Ground truth enters scoring only after the decision.
        const auto next=(i+1)%12;
        const double err=std::abs(displayed-(20+double(next<=6 ? next : 12-next)/4));
        absolute+=err;
        if (frame.hint) { ++timely; assisted+=err; }
    }
    const double wall=std::chrono::duration<double>(Clock::now()-begin).count();
    const double busy=platform::cpu_seconds()-cpu;
    const auto peak=platform::peak_bytes();
    std::sort(latency.begin(),latency.end());
    std::cout<<std::setprecision(10)<<"{\"mode\":\""<<name<<"\",\"count\":"<<count
        <<",\"sum_c\":"<<checksum<<",\"issued\":"<<issued<<",\"timely\":"<<timely
        <<",\"corrected\":"<<corrected<<",\"mae_c\":"<<absolute/count
        <<",\"hint_mae_c\":"<<(timely ? std::to_string(assisted/timely) : "null")
        <<",\"p50_ns\":"<<latency[count/2-1]<<",\"p95_ns\":"<<latency[count*95/100-1]
        <<",\"p99_ns\":"<<latency[count*99/100-1]<<",\"per_s\":"<<count/wall
        <<",\"cpu_s\":"<<busy<<",\"wall_s\":"<<wall<<",\"peak_bytes\":"<<peak<<"}\n";
}
