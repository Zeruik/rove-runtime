// SPDX-License-Identifier: MIT
// Local synthetic observations. All reads follow an unconsumed tick.
#include <rove/recovery.hpp>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace rove::recovery::v1;
namespace wire = rove::wire;
using Box = Inbox<Policy::demand>;
using Pair = std::array<wire::Frame,2>;
static_assert(Box::capacity==2,"one pair only");
constexpr U ms=1000000;
constexpr Route owner{53,2,7};
constexpr Grant grant{owner,1950*ms,350*ms,20*ms,true};

void require(bool value,int line) {
    if (!value) throw std::logic_error("demand edge line "+std::to_string(line));
}
#define CHECK(x) require((x),__LINE__)

wire::Frame frame(U tick,double value) {
    return wire::encode(wire::Kind::temperature,{tick,100*tick*ms,value,0.04});
}

void put(Box& box,U tick,double value,Route route=owner) {
    const auto f=frame(tick,value);
    CHECK(box.pulse(route,tick,100*tick*ms,&f));
}

Box::Delivery take(Box& box,U t,Route route=owner) {
    Box::Delivery d;
    d.count=1;
    d.history[0]=frame(1,99);
    CHECK(box.next(route,d,[=]{return t*ms;}));
    CHECK(!d.count && d.history==Pair{});
    if (d.notice) {
        const auto& n=*d.notice;
        CHECK(n.route.session==route.session && n.route.reader==route.reader);
        CHECK(n.route.generation==route.generation && n.tick==d.tick);
    }
    return d;
}

Pair ask(Box& box,Route route,U tick,U t,Reply expected) {
    Pair out{frame(1,97),frame(2,98)};
    const auto reply=box.request(Request{route,tick},out,[=]{return t*ms;});
    CHECK(reply==expected);
    if (reply!=Reply::ok) CHECK(out==Pair{});
    return out;
}

void one_shot() {
    Box box(grant);
    ask(box,owner,1,1,Reply::unavailable);
    for (U i=1;i<=7;++i) put(box,i,20);
    put(box,8,23);
    for (U i=9;i<=11;++i) put(box,i,23);
    ask(box,owner,11,1101,Reply::unavailable);
    const auto d=take(box,1160);
    CHECK(d.current && d.current->sequence==11 && d.current->celsius==23);
    CHECK(d.notice && d.notice->changes==1 && (d.notice->flags & changed));
    CHECK(d.notice->first_skip==1 && d.notice->last_skip==10);
    // Request the receipt tick, not the event sequence. #7 is too old to display.
    ask(box,owner,8,1161,Reply::unavailable);
    ask(box,owner,12,1162,Reply::unavailable);
    const Pair expected{frame(7,20),frame(8,23)};
    CHECK(ask(box,owner,11,1163,Reply::ok)==expected);
    ask(box,owner,11,1164,Reply::unavailable);
    put(box,12,23);
    const auto next=take(box,1208);
    CHECK(next.current && next.current->sequence==12 && !next.notice);
    ask(box,owner,12,1209,Reply::unavailable);
}

void overwrite() {
    Box box(grant);
    put(box,1,20);
    put(box,2,23);
    put(box,3,20);
    put(box,4,20);
    const auto d=take(box,408);
    const auto& n=d.notice.value();
    CHECK(box.peak()==2 && n.changes==2 && (n.flags & overflow));
    CHECK(n.evicted==2 && n.lost_pairs==1 && d.current && d.current->sequence==4);
    const Pair expected{frame(2,23),frame(3,20)};
    CHECK(ask(box,owner,4,409,Reply::ok)==expected);

    // Ignore one receipt. A new jump invalidates that request immediately.
    put(box,5,21);
    CHECK(take(box,508).notice.value().changes==1);
    put(box,6,20);
    ask(box,owner,5,601,Reply::unavailable);
    ask(box,owner,6,602,Reply::unavailable);
    const auto next=take(box,608);
    CHECK(next.notice && next.notice->changes==1);
    const Pair fresh{frame(5,21),frame(6,20)};
    CHECK(ask(box,owner,6,609,Reply::ok)==fresh);

    put(box,7,25);
    CHECK(take(box,708).notice.value().changes==1);
    CHECK(box.pulse(owner,8,800*ms,nullptr));
    ask(box,owner,7,801,Reply::unavailable);
    CHECK(take(box,808).notice.value().flags & disconnected);
    put(box,9,19);
    const auto linked=take(box,908);
    CHECK(linked.notice && (linked.notice->flags & restored) && !linked.notice->changes);
    ask(box,owner,9,909,Reply::unavailable);
}

void isolation() {
    auto limited=grant;
    limited.history=false;
    Box current(limited);
    put(current,1,20);
    put(current,2,26);
    const auto live=take(current,208);
    CHECK(live.current && live.current->celsius==26 && !current.peak());
    CHECK(live.notice && !live.notice->changes && !(live.notice->flags & changed));
    ask(current,owner,2,209,Reply::denied);

    Box a(grant);
    put(a,1,18);
    put(a,2,19);
    CHECK(take(a,208).notice.value().changes==1);
    for (Route foreign:{Route{54,2,7},Route{53,3,7},Route{53,2,8}}) {
        auto alt=grant;
        alt.route=foreign;
        Box b(alt);
        put(b,1,28,foreign);
        put(b,2,30,foreign);
        CHECK(take(b,208,foreign).notice.value().changes==1);
        ask(b,owner,2,209,Reply::denied);
        ask(a,foreign,2,209,Reply::denied);
        b.revoke();
        ask(b,foreign,2,210,Reply::expired);
    }
    const Pair expected{frame(1,18),frame(2,19)};
    CHECK(ask(a,owner,2,211,Reply::ok)==expected);
}

void lifetime() {
    for (U invalid:{207u,1950u,1951u}) {
        Box box(grant);
        put(box,1,20);
        put(box,2,22);
        CHECK(take(box,208).notice.value().changes==1);
        ask(box,owner,2,invalid,Reply::expired);
        ask(box,owner,2,209,Reply::expired);
        CHECK(!box.pulse(owner,3,300*ms,nullptr));
    }
}
}

int main() {
    one_shot();
    overwrite();
    isolation();
    lifetime();
    std::cout<<"Demand edges passed\n";
}
