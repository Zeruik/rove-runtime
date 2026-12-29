// SPDX-License-Identifier: MIT
// Local synthetic readings. Synchronization uses completion signals, never sleeps.
#include <rove/worker.hpp>
#include <array>
#include <future>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace rove::delivery::v1;
using T=rove::Temperature;
using Box=WorkerInbox<T,8,2>;
constexpr Grant granted{1,rove::max_time,rove::max_time,true,false};

void check(bool ok,int line) {
    if (!ok) throw std::logic_error("worker edge line "+std::to_string(line));
}
#define CHECK(x) check(static_cast<bool>(x),__LINE__)

T sample(Box& b,Time seq,double value) {
    return {seq,b.now(),value,0.04};
}
void exact(const Receipt<T>& r,Code code,const T& t) {
    CHECK(r.code==code && r.value && r.sequence==t.sequence);
    CHECK(r.value->sequence==t.sequence && r.value->stamp_ns==t.stamp_ns);
    CHECK(r.value->celsius==t.celsius && r.value->variance==t.variance);
}
void absent(const Receipt<T>& r,Code code) {
    CHECK(r.code==code && !r.value);
}

void isolation() {
    auto unsupported=granted;
    unsupported.hints=true;
    bool rejected=false;
    try { Box invalid(unsupported); (void)invalid; }
    catch (const std::invalid_argument&) { rejected=true; }
    CHECK(rejected);
    Box a(granted),b(granted);
    auto live=granted;
    live.history=false;
    Box restricted(live);
    absent(a.read(),Code::empty);
    const auto x=sample(a,1,19), y=sample(b,1,25), z=sample(restricted,1,23);
    CHECK(a.offer(x)==Offer::accepted && b.offer(y)==Offer::accepted);
    CHECK(restricted.offer(z)==Offer::accepted);
    for (int i=0;i<4;++i) absent(restricted.recover(1),Code::denied);
    exact(restricted.read(),Code::live,z);
    exact(a.recover(1),Code::history,x);
    exact(a.recover(1),Code::history,x);
    absent(a.recover(1),Code::limited);
    exact(a.read(),Code::live,x);
    absent(a.read(),Code::empty);
    CHECK(a.fresh(1));
    CHECK(a.offer(x)==Offer::invalid);
    absent(a.recover(1),Code::limited);
    auto invalid=sample(a,2,30);
    invalid.variance=-1;
    CHECK(a.offer(invalid)==Offer::invalid);
    absent(a.recover(1),Code::limited);
    absent(a.read(),Code::empty);
    const auto next=sample(a,2,21);
    CHECK(a.offer(next)==Offer::accepted);
    CHECK(!a.fresh(1) && a.fresh(2));
    exact(a.recover(1),Code::history,x);
    exact(a.recover(2),Code::history,next);
    absent(a.recover(1),Code::limited);
    CHECK(a.cancel() && !a.cancel());
    absent(a.read(),Code::denied);
    absent(a.recover(2),Code::denied);
    CHECK(!a.fresh(2));
    CHECK(a.offer(sample(a,3,24))==Offer::closed);
    exact(b.read(),Code::live,y);
    exact(b.recover(1),Code::history,y);
    exact(b.recover(1),Code::history,y);
    absent(b.recover(1),Code::limited);
}

void bounded() {
    Box b(granted);
    std::array<T,10> records{};
    for (Time i=1;i<=records.size();++i) {
        records[i-1]=sample(b,i,20+static_cast<double>(i)/8.0);
        CHECK(b.offer(records[i-1])==Offer::accepted);
    }
    absent(b.recover(2),Code::evicted);
    exact(b.recover(3),Code::history,records[2]);
    absent(b.recover(10),Code::limited);
    const auto current=b.read();
    exact(current,Code::live,records.back());
    CHECK(current.skipped==9);
    absent(b.read(),Code::empty);
}

void shared_limit() {
    Box b(granted);
    const auto x=sample(b,1,22);
    CHECK(b.offer(x)==Offer::accepted);
    std::array<std::future<Receipt<T>>,4> work;
    std::promise<void> start;
    auto gate=start.get_future().share();
    for (auto& task:work) {
        task=std::async(std::launch::async,[&b,gate] {
            gate.wait();
            return b.recover(1);
        });
    }
    start.set_value();
    unsigned allowed=0;
    for (auto& task:work) {
        const auto r=task.get();
        if (r.code==Code::history) { exact(r,Code::history,x); ++allowed; }
        else absent(r,Code::limited);
    }
    CHECK(allowed==2);
    exact(b.read(),Code::live,x);
}

// Fault injection only. Hold validation inside a competing offer until signalled.
struct HeldValue {
    Time sequence, stamp_ns;
    static inline std::promise<void> entered, release;
    bool valid() const {
        entered.set_value();
        release.get_future().wait();
        return true;
    }
};
void contention() {
    WorkerInbox<HeldValue,2,1> box(granted);
    auto ready=HeldValue::entered.get_future();
    auto pending=std::async(std::launch::async,[&] { return box.offer({1,0}); });
    ready.wait();
    auto result=box.offer({2,0});
    HeldValue::release.set_value();
    CHECK(result==Offer::busy && pending.get()==Offer::accepted);
    CHECK(box.read().sequence==1);
    CHECK(box.recover(2).code==Code::missing);
    CHECK(box.recover(1).code==Code::limited);
}

void revoke_race() {
    Box b(granted);
    const auto x=sample(b,1,20);
    CHECK(b.offer(x)==Offer::accepted);
    std::promise<void> start,closed;
    auto gate=start.get_future().share();
    auto revoked=closed.get_future();
    auto reader=std::async(std::launch::async,[&b,gate,&revoked,x] {
        gate.wait();
        const auto raced=b.read();
        revoked.wait();
        // The raced read may have linearized before cancellation. Later
        // accesses have a happens-before edge from cancel's return.
        if (raced.code==Code::live) exact(raced,Code::live,x);
        else absent(raced,Code::denied);
        absent(b.read(),Code::denied);
        absent(b.recover(1),Code::denied);
        CHECK(!b.fresh(1));
        CHECK(b.offer(sample(b,2,24))==Offer::closed);
    });
    start.set_value();
    const bool first=b.cancel();
    closed.set_value();
    reader.get();
    CHECK(first && !b.cancel());
}
}

int main() {
    isolation();
    bounded();
    shared_limit();
    contention();
    revoke_race();
    std::cout<<"Worker inbox edges passed\n";
}
