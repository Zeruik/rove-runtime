// SPDX-License-Identifier: MIT
#include <rove/display.hpp>
#include <rove/notice.hpp>
#include <iostream>

using namespace rove;
using namespace rove::display;
using Board=Panel<2,3>;
static void check(bool ok) { if(!ok) throw std::logic_error("display invariant"); }
constexpr Demand requested{0,350,true,0.25};
constexpr Grant grant{0,max_time,350,true,0.25};

static void notice_budget() {
    namespace n=rove::notice::v1;
    auto intent=n::encode({n::Kind::intent,1,3,9,288,0,100,500,0.25,0.25});
    n::Stream denied(288);
    check(!denied.consume(intent) && !denied.complete());
    n::Stream limited(287,true);
    check(!limited.consume(intent));
    n::Stream stream(288,true);
    check(stream.consume(intent) && stream.room(n::Kind::hint));
    check(stream.consume(n::encode({n::Kind::hint,0,3,9,1,150,200,245,21,0.25}))
          && !stream.room(n::Kind::close) && stream.room(n::Kind::invalidate));
    check(stream.consume(n::encode({n::Kind::invalidate,0,3,9,1,245,200}))
          && !stream.room(n::Kind::notice) && stream.room(n::Kind::close));
    check(stream.consume(n::encode({n::Kind::close,1,3,9,0,500}))
          && stream.complete() && stream.bytes()==288);
    check(!stream.consume(intent) && !stream.complete());
}

static void expiry_edge() {
    Board p(100);
    auto a=p.subscribe({0,100,true,0.25},grant).value();
    auto b=p.subscribe({0,105,true,0.25},grant).value();
    for(Tick i=1;i<=2;i++) {
        Tick t=i*100;
        check(p.advance(t+5) && p.observe({0,i,t,t+5,t+5,20+double(i)}));
    }
    Hint h{0,2,205,300,310,22,0.1,1};
    check(p.advance(206) && p.offer(b,h) && p.offer(a,h));
    check(p.advance(300) && p.read(a)->speculative && p.read(b)->speculative);
    check(p.read(a)->hint_visible==206);
    check(p.advance(301) && !p.read(a) && p.read(b)->speculative);
}

static void boundaries() {
    Board p(100), foreign(100);
    check(!p.subscribe(requested,{0,500,350}));
    check(!p.subscribe(requested,{1,500,350,true,0.25}));
    check(!p.subscribe(requested,{0,500,350,true,0.2}));
    check(!p.subscribe(requested,{0,500,349,true,0.25}));
    auto a=p.subscribe(requested,grant).value();
    auto b=p.subscribe({0,350},{0,301,350}).value();
    auto c=p.subscribe({1,350},{1,500,350}).value();
    check(!p.subscribe(requested,grant));
    check(!foreign.revoke(a));
    auto fresh=foreign.subscribe(requested,grant).value();
    check(!p.revoke(fresh));
    auto input=[&](Tick i) {
        Tick t=i*100;
        check(p.advance(t+8));
        check(p.observe({0,i,t,t+3,t+8,21}));
        check(p.observe({1,i,t,t+3,t+8,58}));
    };
    input(1);
    input(2);
    Hint hint{0,2,208,300,345,22,0.1,1};
    check(!p.offer(b,hint) && !p.offer(c,hint) && p.offer(a,hint));
    check(!p.read(a)->speculative && p.advance(300));
    check(p.read(a)->speculative && !p.read(b)->speculative);
    check(p.read(c)->measured.value==58 && p.read(a)->measured.value==21);
    check(p.advance(301) && !p.read(b) && !p.revoke(b));
    check(p.advance(345) && !p.read(a)->speculative);
    auto replacement=p.subscribe(requested,grant).value();
    check(!p.read(replacement) && !p.read(b));
    input(4);
    input(5);
    Hint h{0,5,508,600,645,22,0.1,1};
    auto bad=h;
    bad.width=0.26;
    check(!p.offer(a,bad) && !p.offer(a,h));
    check(p.offer(replacement,h) && p.advance(600));
    check(!p.read(a)->speculative && p.read(replacement)->speculative);
    check(p.gap(0) && !p.read(replacement)->speculative);
    input(6);
    check(!p.offer(a,{0,6,608,700,745,22,0.1,1}));
    input(7);
    check(p.offer(a,{0,7,708,800,845,22,0.1,1}));
    check(!p.observe({0,7,700,703,708,21}));
    check(p.advance(800) && !p.read(a)->speculative);
    check(p.advance(1050) && p.read(a) && p.advance(1051) && !p.read(a));
    check(!p.advance(800) && !p.read(a) && !p.advance(1100));
    check(!p.subscribe(requested,grant));
}

static Tick replay() {
    Board p(100);
    InlineRuntime graph;
    auto w=graph.add_node("/room"), r=graph.add_node("/archive");
    auto topic=graph.advertise(w,"/temperature");
    auto archive=graph.subscribe(r,"/temperature",1,Overflow::reject);
    graph.transition(w,State::active);
    graph.transition(r,State::active);
    auto a=p.subscribe(requested,grant).value();
    auto b=p.subscribe({0,350},grant).value();
    auto slow=p.subscribe({1,350},{1,max_time,350}).value();
    Tick digest=0;
    for(Tick i=1;i<=1000000;i++) {
        Tick t=i*100;
        double x=20+double(i%5);
        check(graph.publish(topic,{i,t,x,0.04})==Result::accepted);
        auto actual=graph.take(archive);
        check(actual && actual->sequence==i && actual->stamp_ns==t && actual->celsius==x);
        check(p.advance(t+8) && p.observe({0,i,t,t+3,t+8,actual->celsius}));
        check(p.observe({1,i,t,t+3,t+8,55}));
        check(!p.read(a)->speculative);
        bool offered=p.offer(a,{0,i,t+8,t+100,t+145,x+1,0.1,1});
        check(offered==(i%1000!=1));
        check(p.advance(t+100));
        auto value=p.read(a).value();
        check(bool(value.speculative)==offered && value.measured.sequence==i);
        check(p.read(b)->measured.value==x && !p.read(b)->speculative);
        Tick shown=offered ? Tick(value.speculative->estimate) : Tick(value.measured.value);
        check(shown==Tick(x)+offered);
        digest=digest*131+i*37+shown;
        if(i%1000==0) {
            check(p.read(slow)->measured.sequence==i && p.read(slow)->measured.value==55);
            auto revoked=a;
            check(p.revoke(a));
            a=p.subscribe(requested,grant).value();
            check(!p.read(a) && !p.read(revoked) && !p.revoke(revoked));
            check(!p.offer(revoked,{0,i,t+8,t+100,t+145,0,0.1,1}));
        }
    }
    check(graph.topic(topic).accepted==1000000);
    return digest;
}

// Test fixture only, not a transport. One fresh panel per trace.
static int stream() {
    Board p(100000);
    Grant permit{0,max_time,350000,true,0.25};
    auto a=p.subscribe({0,350000,true,0.25},permit).value();
    auto b=p.subscribe({0,350000},permit).value();
    std::cout.precision(17);
    for (Tick i=1;i<=400;i++) {
        bool linked, hinted;
        double x,estimate,width;
        if (!(std::cin>>linked>>x>>hinted>>estimate>>width)) return 2;
        Tick t=i*100000;
        check(p.advance(t+8000));
        if (linked) check(p.observe({0,i,t,t+3000,t+8000,x}));
        else check(p.gap(0));
        check(p.advance(t+20000));
        if (hinted) {
            Hint h{0,i,t+20000,t+100000,t+145000,estimate,width,1};
            check(!p.offer(b,h) && p.offer(a,h) && !p.read(a)->speculative);
        }
        check(p.advance(t+100000));
        auto measured=p.read(b), assisted=p.read(a);
        check(bool(measured)==bool(assisted));
        if (!measured) {
            std::cout<<"-\n";
            continue;
        }
        check(!measured->speculative && !measured->hint_visible);
        check(assisted->measured.value==measured->measured.value);
        check(assisted->measured.sequence==measured->measured.sequence);
        check(bool(assisted->speculative)==hinted);
        std::cout<<measured->measured.sequence<<" "<<measured->measured.value<<" "
                 <<(hinted ? assisted->speculative->estimate : assisted->measured.value)<<"\n";
    }
    return 0;
}

int main(int argc, char** argv) {
    if (argc==2 && std::string(argv[1])=="--replay") return stream();
    notice_budget();
    expiry_edge();
    boundaries();
    auto result=replay();
    check(result==replay());
    std::cout<<"{\"passes\":2,\"observations_per_pass\":1000000,\"revocations_per_pass\":1000,"
             <<"\"panel_bytes\":"<<sizeof(Board)<<",\"display_checksum\":"<<result<<"}\n";
}
