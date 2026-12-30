// SPDX-License-Identifier: MIT
#include <rove/resource_policy.hpp>
#include <chrono>
#include <iostream>
#include <vector>

namespace {
using namespace rove::resource::v1;
void require(bool value,int line) {
    if (!value) throw std::logic_error("resource policy line "+std::to_string(line));
}
#define CHECK(...) require((__VA_ARGS__),__LINE__)

// Same envelope validation. Separate transition table, absolute recovery time,
// and fixed or supply-dependent lane ceiling. No calls to Policy.
template<bool fixed> class Ordinary {
    detail::Stream stream{7,41};
    enum class Phase { blocked, waiting, open };
    Phase phase=Phase::blocked;
    Tick ready_at=0;
public:
    Advice update(Tick now,const std::optional<Observation>& sample) {
        bool linked=false;
        auto error=stream.validate(now,sample,linked);
        if (!linked) phase=Phase::blocked;
        if (error) return {Mode::unknown,*error,{0,0},0};
        const auto& x=*sample;
        const bool ac=x.supply==Supply::external;
        const auto slots=x.available->slots, kib=x.available->kib;
        const auto temp=*x.temperature_mc;
        const auto mw=*x.draw_mw;
        const auto charge=x.charge_permille.value_or(0), seconds=x.remaining_s.value_or(0);
        Reason why=Reason::ready;
        if (slots<2 || kib<128) why=Reason::reserve_short;
        else if (slots<3 || kib<192) why=Reason::no_spare;
        else if (temp>79999) why=Reason::hot;
        else if (mw>29999) why=Reason::draw;
        else if (!ac && charge<201) why=Reason::low_charge;
        else if (!ac && seconds<601) why=Reason::short_runtime;
        else if (phase!=Phase::open && !(temp<=70000 && mw<=22000 &&
                 (ac || (charge>=250 && seconds>=900)))) why=Reason::hysteresis;
        if (why!=Reason::ready) phase=Phase::blocked;
        else if (phase==Phase::blocked) {
            ready_at=now+1000;
            phase=Phase::waiting;
        } else if (phase==Phase::waiting && x.captured_ms>=ready_at) phase=Phase::open;
        if (phase==Phase::waiting) why=Reason::settling;
        if (phase!=Phase::open) return {Mode::foreground,why,{0,0},x.until_ms};
        if (!fixed && ac && slots>=4 && kib>=256)
            return {Mode::expanded,why,{2,128},x.until_ms};
        return {Mode::limited,why,{1,64},x.until_ms};
    }
};

struct Event {
    const char* name;
    Tick now;
    std::optional<Observation> input;
    Reason why;
    unsigned lanes;
};
std::vector<Event> fixture() {
    using R=Reason;
    std::vector<Event> v;
    Tick seq=0;
    auto row=[&](const char* name,Tick t,R why,unsigned lanes=0)->Observation& {
        Observation o{1,7,41,++seq,t,t+1500,Supply::external,{},{},22000,70000,Capacity{4,256}};
        v.push_back({name,t,o,why,lanes});
        return *v.back().input;
    };
    auto battery=[&](const char* name,Tick t,R why,unsigned lanes=0)->Observation& {
        auto& o=row(name,t,why,lanes);
        o.supply=Supply::battery;
        o.charge_permille=250;
        o.remaining_s=900;
        return o;
    };
    v.push_back({"startup",0,{},R::missing,0});
    row("external",0,R::settling);
    row("just-before",999,R::settling);
    row("external-ready",1000,R::ready,2);
    row("warm-band",1100,R::ready,2).temperature_mc=79999;
    row("hot",1200,R::hot).temperature_mc=80000;
    row("still-warm",1300,R::hysteresis).temperature_mc=70001;
    row("cool",1400,R::settling);
    auto& delayed=row("old-capture",2400,R::settling);
    delayed.captured_ms=1400;
    delayed.until_ms=2900;
    row("cool-confirmed",2401,R::ready,2);
    row("one-kib-short",2450,R::ready,1).available=Capacity{4,255};
    row("external-max",2500,R::ready,2).available=Capacity{~0u,~0u};
    row("high-draw",2600,R::draw).draw_mw=30000;
    row("draw-band",2700,R::hysteresis).draw_mw=22001;
    row("recover",2800,R::settling);
    row("recovered",3800,R::ready,2);
    battery("unplug",3900,R::settling);
    battery("battery-ready",4900,R::ready,1);
    auto& band=battery("battery-band",5000,R::ready,1);
    band.charge_permille=201;
    band.remaining_s=601;
    battery("low-charge",5100,R::low_charge).charge_permille=200;
    battery("charge-band",5200,R::hysteresis).charge_permille=249;
    battery("short-estimate",5300,R::short_runtime).remaining_s=600;
    battery("estimate-band",5400,R::hysteresis).remaining_s=899;
    battery("charge-ok",5500,R::settling);
    battery("battery-recovered",6500,R::ready,1);
    battery("no-estimate",6600,R::incomplete).remaining_s.reset();
    battery("empty",6700,R::low_charge).charge_permille=0;
    battery("bad-permille",6800,R::malformed).charge_permille=1001;
    row("unknown-supply",6900,R::incomplete).supply=Supply::unknown;
    row("no-capacity",7000,R::incomplete).available.reset();
    row("no-temperature",7100,R::incomplete).temperature_mc.reset();
    row("no-power",7200,R::incomplete).draw_mw.reset();
    row("too-small",7300,R::reserve_short).available=Capacity{1,127};
    row("only-foreground",7400,R::no_spare).available=Capacity{2,128};
    row("no-whole-lane",7500,R::no_spare).available=Capacity{4,191};
    row("start-again",7600,R::settling);
    row("lease-gap",9100,R::settling);
    ++seq;
    row("sequence-gap",10100,R::settling);
    row("ready-again",11100,R::ready,2);
    auto& duplicate=row("duplicate",11200,R::stale);
    --duplicate.sequence;
    row("wrong-session",11300,R::foreign).session=42;
    row("wrong-node",11400,R::foreign).node=8;
    row("wrong-schema",11500,R::schema).schema=2;
    row("clock-rewind",11499,R::clock);
    row("future-capture",11600,R::malformed).captured_ms=11601;
    row("excess-lease",11700,R::malformed).until_ms=13201;
    auto& old=row("expired",11800,R::expired);
    old.captured_ms=11700;
    old.until_ms=11800;
    row("regressing-capture",11900,R::malformed).captured_ms=11699;
    row("zero-power-known",12000,R::settling).draw_mw=0;
    row("restored",13000,R::ready,2);
    v.push_back({"stream-missing",13100,{},R::missing,0});
    row("after-missing",14000,R::settling);
    row("final",15000,R::ready,2);
    return v;
}

const char* reason(Reason r) {
    constexpr const char* names[]={"clock","missing","foreign","schema","stale","malformed",
        "expired","incomplete","reserve_short","no_spare","hot","draw","low_charge",
        "short_runtime","hysteresis","settling","ready"};
    return names[static_cast<unsigned>(r)];
}
const char* mode(Mode m) {
    constexpr const char* names[]={"unknown","foreground","limited","expanded"};
    return names[static_cast<unsigned>(m)];
}
void verify(const std::vector<Event>& events) {
    Policy policy(7,41);
    Ordinary<true> fixed;
    Ordinary<false> reference;
    Mode before=Mode::unknown,prior=Mode::unknown;
    unsigned transitions=0,base_changes=0;
    for (const auto& event:events) {
        auto x=policy.update(event.now,event.input);
        const auto y=reference.update(event.now,event.input);
        const auto z=fixed.update(event.now,event.input);
        if (x.reason!=event.why) throw std::logic_error(event.name);
        CHECK(x.background.slots==event.lanes && x.background.kib==64*event.lanes);
        CHECK(x.mode==y.mode && x.reason==y.reason && x.until_ms==y.until_ms &&
              x.background.slots==y.background.slots && x.background.kib==y.background.kib);
        CHECK(z.reason==x.reason && z.until_ms==x.until_ms);
        CHECK(z.background.slots==std::min(1u,event.lanes) && z.background.kib==64*z.background.slots);
        CHECK(z.mode==(x.mode==Mode::expanded ? Mode::limited : x.mode));
        CHECK((x.mode==Mode::unknown)==(event.why<=Reason::incomplete));
        if (x.mode==Mode::unknown) CHECK(!x.until_ms);
        else CHECK(x.until_ms==event.input->until_ms && event.now<x.until_ms);
        if (event.lanes) {
            CHECK(event.input->available->slots>=2+event.lanes);
            CHECK(event.input->available->kib>=128+64*event.lanes);
        }
        transitions+=before!=x.mode;
        base_changes+=prior!=z.mode;
        before=x.mode;
        prior=z.mode;
        std::cout<<"{\"event\":\""<<event.name<<"\",\"ms\":"<<event.now
                 <<",\"seq\":"<<(event.input?event.input->sequence:0)
                 <<",\"cause\":\""<<reason(x.reason)<<"\",\"policy_and_reference\":\""
                 <<mode(x.mode)<<"\",\"fixed\":\""<<mode(z.mode)<<"\",\"until_ms\":"<<x.until_ms
                 <<",\"slots\":"<<x.background.slots<<",\"kib\":"<<x.background.kib<<"}\n";
    }
    std::cout<<"{\"events\":"<<events.size()<<",\"transitions\":"<<transitions
             <<",\"fixed_transitions\":"<<base_changes<<",\"observation_bytes\":"<<sizeof(Observation)
             <<",\"policy_bytes\":"<<sizeof(Policy)<<",\"reference_bytes\":"<<sizeof(reference)
             <<",\"fixed_bytes\":"<<sizeof(fixed)<<",\"advice_bytes\":"<<sizeof(Advice)<<"}\n";
}
template<class Factory>
unsigned bench(const std::vector<Event>& events,int round,const char* name,Factory make) {
    unsigned sum=0;
    auto start=std::chrono::steady_clock::now();
    for (int i=0;i<128;++i) {
        auto p=make();
        for (const auto& e:events) {
            const auto x=p.update(e.now,e.input);
            sum+=unsigned(x.mode)+unsigned(x.reason)*4+x.background.kib+x.background.slots+
                 unsigned(x.until_ms);
        }
    }
    auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now()-start).count();
    std::cout<<"{\"round\":"<<round<<",\"mode\":\""<<name<<"\",\"calls\":"<<events.size()*128
             <<",\"ns\":"<<ns<<",\"checksum\":"<<sum<<"}\n";
    return sum;
}
} // namespace
int main() {
    const auto events=fixture();
    verify(events);
    for (int i=0;i<6;++i) {
        unsigned sums[3]{};
        for (int j=0;j<3;++j) {
            switch ((i+j)%3) {
            case 0:sums[0]=bench(events,i,"policy",[]{return Policy(7,41);});break;
            case 1:sums[1]=bench(events,i,"reference",[]{return Ordinary<false>{};});break;
            case 2:sums[2]=bench(events,i,"fixed",[]{return Ordinary<true>{};});break;
            }
        }
        CHECK(sums[0]==sums[1] && sums[0]!=sums[2]);
    }
}
