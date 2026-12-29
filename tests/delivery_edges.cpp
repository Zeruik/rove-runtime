// SPDX-License-Identifier: MIT
// Local synthetic values only. Independent deterministic SDK contract checks.
#include <rove/delivery.hpp>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace rove::delivery::v1;
using U=std::uint64_t;
using Topic=Channel<rove::Temperature,2,3>;
constexpr Grant archive{1,10,100,true,false};
constexpr Grant display{1,10,100,false,false};

void check(bool ok,int line) {
    if (!ok) throw std::logic_error("delivery edge line "+std::to_string(line));
}
#define CHECK(x) check(static_cast<bool>(x),__LINE__)

rove::Temperature sample(U seq,U time) {
    return {seq,time,20.0+static_cast<double>(seq)/8,0.04};
}
template<class R>
void none(const R& result,Code code) {
    CHECK(result.code==code && !result.value);
}
template<class R>
void exact(const R& result,Code code,U seq,U time) {
    CHECK(result.code==code && result.value);
    const auto expected=sample(seq,time);
    const auto& got=*result.value;
    CHECK(got.sequence==seq && got.stamp_ns==time);
    CHECK(got.celsius==expected.celsius && got.variance==expected.variance);
}

void grants() {
    Topic c,other;
    CHECK(!c.subscribe(Grant{1,0,100,true,false},1));
    CHECK(!c.subscribe(Grant{2,10,100,true,false},1));
    CHECK(!c.subscribe(Grant{1,10,1,true,false},1));
    const auto a=c.subscribe(archive,1);
    const auto b=c.subscribe(display,1);
    const auto foreign=other.subscribe(archive,1);
    CHECK(a && b && foreign && !c.subscribe(archive,1));
    none(c.read(a,1),Code::empty);
    CHECK(c.publish(sample(1,2),2));
    none(c.read(foreign,2),Code::denied);
    none(c.recover(foreign,1,2),Code::denied);
    CHECK(!c.cancel(foreign));
    none(c.recover(b,1,2),Code::denied);
    exact(c.read(b,2),Code::live,1,2);
    CHECK(c.cancel(a) && !c.cancel(a));
    const auto next=c.subscribe(archive,3);
    CHECK(next);
    none(c.read(next,3),Code::empty);
    none(c.recover(next,1,3),Code::denied);
    CHECK(c.publish(sample(2,4),4));
    none(c.read(a,4),Code::denied);
    none(c.recover(a,2,4),Code::denied);
    CHECK(!c.cancel(a));
    const auto live=c.read(next,4);
    exact(live,Code::live,2,4);
    CHECK(live.skipped==0);
    exact(c.recover(next,2,4),Code::history,2,4);
    exact(c.read(b,4),Code::live,2,4);
}

void ring() {
    Topic c;
    const auto slow=c.subscribe(archive,1);
    const auto fast=c.subscribe(display,1);
    CHECK(slow && fast);
    for (U i=1;i<=8;++i) {
        CHECK(c.publish(sample(i,i+1),i+1));
        const auto live=c.read(fast,i+1);
        exact(live,Code::live,i,i+1);
        CHECK(!live.skipped);
    }
    none(c.recover(slow,5,9),Code::evicted);
    for (U i=6;i<=8;++i) exact(c.recover(slow,i,9),Code::history,i,i+1);
    none(c.recover(slow,9,9),Code::missing);
    // Historical queries must not consume a live value or reset its gap counter.
    const auto newest=c.read(slow,9);
    exact(newest,Code::live,8,9);
    CHECK(newest.skipped==7);
    CHECK(c.publish(sample(9,10),10));
    none(c.recover(slow,6,10),Code::evicted);
    const auto resumed=c.read(slow,10);
    exact(resumed,Code::live,9,10);
    CHECK(!resumed.skipped);
    none(c.recover(fast,9,10),Code::denied);
}

void deadlines() {
    Topic c;
    const auto a=c.subscribe(archive,1);
    const auto b=c.subscribe(archive,1);
    CHECK(a && b);
    CHECK(c.publish(sample(1,10),15));
    exact(c.read(a,20),Code::live,1,10);
    CHECK(c.fresh(a,1,20));
    CHECK(!c.fresh(a,1,21));
    none(c.read(b,21),Code::stale);
    exact(c.recover(b,1,99),Code::history,1,10);
    none(c.read(a,100),Code::denied);
    none(c.recover(b,1,100),Code::denied);
    none(c.recover(b,1,99),Code::clock);
    none(c.recover(b,1,101),Code::denied);
}

void rollback() {
    Topic c;
    const auto a=c.subscribe(archive,1);
    const auto b=c.subscribe(display,1);
    CHECK(a && b && c.publish(sample(1,2),2));
    none(c.read(b,13),Code::stale);
    // One reader advanced the channel clock. Another cannot rewind freshness.
    none(c.read(a,12),Code::clock);
    none(c.recover(a,1,11),Code::clock);
    CHECK(!c.publish(sample(2,10),10));
}

void hints() {
    Topic c;
    const auto a=c.subscribe(Grant{1,10,100,true,true},1);
    const auto b=c.subscribe(display,1);
    CHECK(a && b && c.publish(sample(1,2),2));
    Estimate e{1,3,6,8,1,31.0,0.125};
    CHECK(!c.suggest(b,e,3) && c.notice(b,3).phase==Phase::denied);
    CHECK(c.suggest(a,e,3) && !c.suggest(a,e,3));
    CHECK(c.notice(a,4).phase==Phase::pending);
    exact(c.read(a,4),Code::live,1,2);
    exact(c.read(b,4),Code::live,1,2);
    CHECK(c.publish(sample(2,6),6));
    const auto n=c.notice(a,6);
    CHECK(n.phase==Phase::corrected && !n.estimate && n.source==1 && n.correction==2);
    CHECK(c.notice(a,6).phase==Phase::none);
    exact(c.recover(a,1,6),Code::history,1,2);
    exact(c.read(a,6),Code::live,2,6);
    CHECK(c.suggest(a,Estimate{2,7,8,9,1,32.0,0.25},7));
    const auto expired=c.notice(a,9);
    CHECK(expired.phase==Phase::invalidated && !expired.estimate);
    CHECK(c.notice(a,8).phase==Phase::clock);
    CHECK(c.notice(a,9).phase==Phase::none);
    none(c.read(a,9),Code::empty);
}

void invalid_samples() {
    Topic c;
    const auto a=c.subscribe(archive,1);
    CHECK(a && c.publish(sample(1,2),2));
    CHECK(!c.publish(sample(1,3),3));
    auto invalid=sample(2,4);
    invalid.variance=-1.0;
    CHECK(!c.publish(invalid,4));
    CHECK(!c.publish(sample(2,6),5));
    const auto first=c.read(a,5);
    exact(first,Code::live,1,2);
    CHECK(!first.skipped);
    CHECK(c.publish(sample(2,6),6));
    exact(c.read(a,6),Code::live,2,6);
}
}

int main() {
    grants();
    ring();
    deadlines();
    rollback();
    hints();
    invalid_samples();
    std::cout<<"Delivery edges passed\n";
}
