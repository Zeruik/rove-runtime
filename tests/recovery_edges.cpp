// SPDX-License-Identifier: MIT
// Deterministic local recovery counterexamples. No real time, devices or I/O.
#include <rove/recovery.hpp>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace rove::recovery::v1;
namespace wire = rove::wire;
constexpr Route owner{41,7,2};
constexpr U ms=1000000, step=100*ms;
constexpr Grant grant{owner,1950*ms,350*ms,20*ms,true};

void require(bool condition,int line) {
    if (!condition) throw std::logic_error("recovery edge line "+std::to_string(line));
}
#define CHECK(condition) require((condition),__LINE__)

wire::Frame frame(U i,double value) {
    return wire::encode(wire::Kind::temperature,{i,i*step,value,0.04});
}

template<Policy P>
void put(Inbox<P>& box,U i,double value,Route route=owner) {
    const auto f=frame(i,value);
    CHECK(box.pulse(route,i,i*step,&f));
}

// Every next() below follows an unconsumed tick, a route mismatch or a stop.
template<Policy P>
auto take(Inbox<P>& box,U time,Route route=owner) {
    typename Inbox<P>::Delivery out;
    CHECK(box.next(route,out,[=]{return time;}));
    CHECK(out.sampled==time && out.count<=box.capacity);
    if (out.notice) {
        const auto& n=*out.notice;
        CHECK(n.route.session==route.session && n.route.reader==route.reader);
        CHECK(n.route.generation==route.generation && n.tick==out.tick);
    }
    return out;
}

template<Policy P>
void denied(Inbox<P>& box,Route route,U time) {
    typename Inbox<P>::Delivery out;
    out.tick=99;
    out.current=wire::decode(frame(1,19)).sample;
    out.notice=Receipt{};
    out.count=1;
    out.history[0]=frame(1,19);
    CHECK(!box.next(route,out,[=]{return time;}));
    CHECK(!out.current && !out.notice && !out.count && !out.tick);
    for (const auto& item:out.history) CHECK(item==wire::Frame{});
}

template<Policy P>
void pause_case(bool return_to_start) {
    Inbox<P> box(grant);
    for (U i=1;i<=6;++i) {
        put(box,i,20);
        const auto d=take(box,i*step+8*ms);
        CHECK(d.current && d.current->sequence==i && !d.notice && !d.count);
    }
    for (U i=7;i<=11;++i)
        put(box,i,(i==8 || (i>8 && !return_to_start))?23:20);
    const auto d=take(box,1160*ms);
    CHECK(d.current && d.current->sequence==11 && d.current->celsius==(return_to_start?20:23));
    const auto& n=d.notice.value();
    CHECK((n.flags & (skipped|changed|late))==(skipped|changed|late));
    CHECK(n.first_skip==7 && n.last_skip==10 && !n.gaps);
    CHECK(n.changes==(return_to_start?2u:1u) && d.count==box.capacity && box.peak()==box.capacity);
    if constexpr (P==Policy::backlog) {
        CHECK(n.evicted==1 && !n.lost_pairs && (n.flags & overflow));
        CHECK(d.history[0]==frame(8,23));
        CHECK(d.history[1]==frame(9,return_to_start?20:23));
        CHECK(d.history[2]==frame(10,return_to_start?20:23));
    } else if (return_to_start) {
        CHECK(n.evicted==2 && n.lost_pairs==1 && (n.flags & overflow));
        CHECK(d.history[0]==frame(8,23) && d.history[1]==frame(9,20));
    } else {
        CHECK(!n.evicted && !n.lost_pairs && !(n.flags & overflow));
        CHECK(d.history[0]==frame(7,20) && d.history[1]==frame(8,23));
    }
    put(box,12,return_to_start?20:23);
    const auto clear=take(box,1208*ms);
    CHECK(clear.current && !clear.notice && !clear.count);
    for (U i=13;i<=16;++i) CHECK(box.pulse(owner,i,i*step,nullptr));
    const auto lost=take(box,1608*ms);
    const auto& gap=lost.notice.value();
    CHECK(!lost.current && !lost.count && gap.first_gap==13 && gap.last_gap==16 && gap.gaps==4);
    CHECK((gap.flags & (disconnected|expired|unavailable))==(disconnected|expired|unavailable));
    put(box,17,26);
    const auto reset=take(box,1710*ms);
    CHECK(reset.current && reset.current->sequence==17 && !reset.count);
    CHECK(reset.notice && reset.notice->flags==restored && !reset.notice->changes);
}

template<Policy P>
void rights() {
    Grant local=grant;
    local.history=false;
    Inbox<P> restricted(local);
    for (U i=1;i<=12;++i) put(restricted,i,i%2?19:24);
    const auto d=take(restricted,1208*ms);
    CHECK(d.current && d.current->sequence==12 && d.notice && (d.notice->flags & skipped));
    CHECK(!restricted.peak() && !d.count);
    CHECK(!d.notice->changes && !(d.notice->flags & changed));
    CHECK(!d.notice->evicted && !d.notice->lost_pairs && !(d.notice->flags & overflow));
    for (const auto& item:d.history) CHECK(item==wire::Frame{});

    Inbox<P> a(grant);
    put(a,1,15);
    put(a,2,16); // exactly one degree is a jump
    for (Route wrong:{Route{40,7,2},Route{41,8,2},Route{41,7,3}}) {
        auto other=grant;
        other.route=wrong;
        Inbox<P> b(other);
        put(b,1,28,wrong);
        put(b,2,30,wrong);
        const auto foreign=frame(3,99);
        CHECK(!a.pulse(wrong,3,300*ms,&foreign));
        denied(a,wrong,201*ms);
        denied(b,owner,201*ms);
        const auto isolated=take(b,208*ms,wrong);
        CHECK(isolated.current && isolated.current->celsius==30 && isolated.count);
        CHECK(isolated.history[0]==frame(1,28));
    }
    const auto actual=take(a,208*ms);
    CHECK(actual.current && actual.current->celsius==16 && actual.count);
    CHECK(actual.history[0]==frame(1,15) && actual.notice.value().changes==1);
}

template<Policy P>
void boundaries() {
    Inbox<P> box(grant);
    put(box,1,20);
    CHECK(box.pulse(owner,2,200*ms,nullptr));
    const auto limit=take(box,450*ms);
    CHECK(limit.current && limit.current->sequence==1);
    CHECK(box.pulse(owner,3,300*ms,nullptr));
    const auto aged=take(box,450*ms+1);
    CHECK(!aged.current && (aged.notice.value().flags & expired));

    Inbox<P> gaps(grant);
    CHECK(gaps.pulse(owner,1,step,nullptr));
    const auto empty=take(gaps,108*ms);
    CHECK(!empty.current && (empty.notice.value().flags & unavailable));
    put(gaps,2,20);
    CHECK(gaps.pulse(owner,3,3*step,nullptr));
    put(gaps,4,25);
    CHECK(gaps.pulse(owner,5,5*step,nullptr));
    put(gaps,6,19);
    const auto split=take(gaps,620*ms);
    const auto& n=split.notice.value();
    CHECK(n.gaps==2 && n.first_gap==3 && n.last_gap==5 && !n.changes);
    CHECK(!(n.flags & (late|changed)) && (n.flags & restored));
    if constexpr (P==Policy::changes) CHECK(!split.count);
    else CHECK(split.count==2 && split.history[0]==frame(2,20) && split.history[1]==frame(4,25));

    for (bool cancel:{false,true}) {
        Inbox<P> b(grant);
        put(b,1,20);
        put(b,2,23);
        if (cancel) b.revoke();
        denied(b,owner,cancel?208*ms:grant.until);
        denied(b,owner,209*ms);
        CHECK(!b.pulse(owner,3,3*step,nullptr));
    }
    Inbox<P> rewind(grant);
    put(rewind,1,22);
    CHECK(take(rewind,250*ms).current.has_value());
    put(rewind,2,23);
    denied(rewind,owner,240*ms);
    denied(rewind,owner,260*ms);
    Inbox<P> future(grant);
    put(future,1,23);
    denied(future,owner,step-1);
}

template<Policy P>
void malformed() {
    auto bad=[](U tick,U capture,wire::Frame f) {
        Inbox<P> box(grant);
        put(box,1,19);
        put(box,2,24);
        CHECK(!box.pulse(owner,tick,capture,&f));
        denied(box,owner,310*ms);
        CHECK(!box.pulse(owner,3,3*step,nullptr));
    };
    bad(2,2*step,frame(2,21));
    bad(1,step,frame(1,21));
    bad(4,4*step,frame(4,21));
    bad(3,3*step,frame(2,21));
    bad(3,3*step+1,frame(3,21));
    bad(3,2*step,wire::encode(wire::Kind::temperature,{3,2*step,21,0.04}));
    bad(3,3*step,wire::encode(wire::Kind::ack,{3,3*step,21,0.04}));
    auto torn=frame(3,21);
    torn[31]^=1;
    bad(3,3*step,torn);
    auto v=grant;
    v.until=0;
    bool refused=false;
    try { Inbox<P> invalid(v); (void)invalid; }
    catch (const std::invalid_argument&) { refused=true; }
    CHECK(refused);
}

template<Policy P>
void exercise() {
    pause_case<P>(false);
    pause_case<P>(true);
    rights<P>();
    boundaries<P>();
    malformed<P>();
}
}

int main() {
    exercise<Policy::backlog>();
    exercise<Policy::changes>();
    std::cout<<"Recovery edges passed for backlog and changes\n";
}
