// SPDX-License-Identifier: MIT
#include <rove/assisted.hpp>
#include "../src/platform.hpp"
#include <chrono>
#include <cstdint>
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

constexpr Ns n=8192;
struct Timing {
    std::vector<Ns> samples;
    Timing(){ samples.reserve(9*n); }
    void add(Clock::time_point a,Clock::time_point b) {
        samples.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(b-a).count());
    }
    void report(const char* key) {
        std::sort(samples.begin(),samples.end());
        std::cout<<",\""<<key<<"_ns\":[";
        for (auto p:{50,95,99}) {
            if(p!=50) std::cout<<',';
            std::cout<<samples[(samples.size()*p+99)/100-1];
        }
        std::cout<<']';
    }
};
struct Trial {
    Timing ingest,assist,select,total;
    void cell(const std::string& wave,const std::string& fault,Strategy strategy,unsigned seed) {
        Dashboard d(strategy);
        Pipe<Temperature> actual("/lab/observed");
        Pipe<Hint> hints("/lab/hints");
        const Ns period=step+(fault=="drift"?10000:0);
        std::uint32_t state=seed;
        auto synth=[&](Ns i) {
            if(wave=="smooth") return 20+2*std::sin(6.283185307179586*double(i+seed)/64);
            if(wave=="step") return 20.+3*((i+seed)/31%2);
            state=1664525u*state+1013904223u;
            return 20+(double(state>>24)-128)/128;
        };
        Ns issued=0, shown=0, expired=0, received=0, corrected=0;
        double error=0, subset=0, paired=0;
        double value=synth(1);
        Temperature last{};
        for(Ns i=1;i<=n;++i) {
            bool lost=fault=="loss" && i%29>=8 && i%29<=10;
            bool defer=fault=="loss" && i%7==0;
            Ns target=(i+1)*period;
            Temperature sample{i,i*period,value,0.01};
            auto a=Clock::now();
            std::optional<Temperature> input;
            if(!lost) input=actual.pass(sample);
            auto b=Clock::now();
            rove::preview::Delivery event;
            std::optional<Hint> queued;
            if(input) {
                event=d.receive(1,{*input,i*period+5*ms});
                if(event.issued) {
                    queued=hints.pass(*event.issued);
                    if(!defer) check(d.deliver(*queued,target));
                }
            }
            auto c=Clock::now();
            auto view=d.view(target,strategy!=Strategy::observations);
            double display=view.hint?view.hint->estimate_c:view.observed.value().sample.celsius;
            auto end=Clock::now();
            ingest.add(a,b); assist.add(b,c); select.add(c,end); total.add(a,end);
            if(!lost) {last=sample; ++received;}
            check(event.accepted==!lost);
            if(event.correction) {
                ++corrected;
                check(event.correction->actual.sample.sequence==i &&
                      event.correction->residual_c==value-event.correction->prior.estimate_c);
            }
            const auto plain=d.view(target);
            check(!plain.hint && !plain.hint_visible_ns);
            for(const auto& frame:{plain,view}) {
                const auto& v=frame.observed.value();
                check(v.sample.sequence==last.sequence && v.sample.stamp_ns==last.stamp_ns &&
                      v.sample.celsius==last.celsius && v.sample.variance==last.variance &&
                      v.visible_ns==last.stamp_ns+5*ms);
            }
            if(queued) {
                ++issued;
                check(queued->source.sample.sequence==i && queued->stamp_ns==target);
                if(defer) {
                    Dashboard probe=d;
                    check(!probe.deliver(*queued,queued->expires_ns) &&
                          !probe.view(queued->expires_ns,true).hint);
                    ++expired;
                }
            }
            check(bool(view.hint)==(queued.has_value() && !defer));
            if(view.hint) {
                check(view.hint_visible_ns==target && view.hint->identity()==queued->identity());
                Dashboard probe=d;
                probe.cancel();
                check(!probe.view(target,true).hint && probe.view(target).observed.has_value());
                probe.reset();
                check(!probe.deliver(*queued,target) && !probe.view(target,true).observed);
            }
            value=synth(i+1);
            error+=std::abs(display-value);
            if(view.hint) {
                ++shown;
                subset+=std::abs(display-value);
                paired+=std::abs(last.celsius-value);
            }
        }
        std::cout<<"{\"wave\":\""<<wave<<"\",\"fault\":\""<<fault<<"\",\"issued\":"<<issued
                 <<",\"received\":"<<received<<",\"corrected\":"<<corrected
                 <<",\"shown\":"<<shown<<",\"expired\":"<<expired<<",\"mae\":"<<error/n;
        if(shown) std::cout<<",\"hint_mae\":"<<subset/shown<<",\"paired_mae\":"<<paired/shown;
        else std::cout<<",\"hint_mae\":null,\"paired_mae\":null";
        std::cout<<'}';
    }
};
int main(int argc,char** argv) {
    const std::map<std::string,Strategy> modes{{"observations",Strategy::observations},
        {"persistence",Strategy::persistence},{"velocity",Strategy::velocity},{"guarded",Strategy::guarded}};
    if(argc!=3 || !modes.count(argv[1])) return 2;
    const std::string s=argv[2];
    if(s!="11" && s!="37" && s!="83") return 2;
    const auto mode=modes.at(argv[1]);
    const auto seed=unsigned(std::stoul(s));
    Trial trial;
    std::cout<<std::setprecision(15)<<"{\"mode\":\""<<argv[1]<<"\",\"seed\":"<<seed<<",\"cells\":[";
    bool first=true;
    const auto cpu=platform::cpu_seconds();
    const auto start=Clock::now();
    for(auto wave:{"smooth","step","noise"}) for(auto fault:{"clean","drift","loss"}) {
        if(!first) std::cout<<',';
        first=false;
        trial.cell(wave,fault,mode,seed);
    }
    auto wall=std::chrono::duration<double>(Clock::now()-start).count();
    auto busy=platform::cpu_seconds()-cpu;
    std::cout<<"],\"cpu_s\":"<<busy<<",\"wall_s\":"<<wall<<",\"per_s\":"<<9*n/wall
             <<",\"peak_bytes\":"<<platform::peak_bytes();
    trial.ingest.report("ingest"); trial.assist.report("assist");
    trial.select.report("select"); trial.total.report("total");
    std::cout<<"}\n";
}
