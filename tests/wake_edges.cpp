// SPDX-License-Identifier: MIT
// Synthetic, process-local wakeups. No polling or sleeps to force a race.
#include <rove/worker.hpp>
#include <rove/wake.hpp>
#include <chrono>
#include <cstdint>
#include <future>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace rove::delivery::v1;
using Clock=std::chrono::steady_clock;
using namespace std::chrono_literals;

void check(bool ok,int line) {
    if (!ok) throw std::logic_error("wake edge line "+std::to_string(line));
}
#define CHECK(x) check(static_cast<bool>(x),__LINE__)

void metadata() {
    WorkerSignal signal;
    const auto until=Clock::now()+2ms;
    const auto empty=signal.wait_until(0,until);
    CHECK(empty.reason==Wake::timeout && empty.generation==0 && Clock::now()>=until);
    CHECK(signal.pulse());
    const auto first=signal.wait_until(0,Clock::now()+1s);
    CHECK(first.reason==Wake::ready && first.generation==1);
    for (unsigned i=0;i<4;++i) CHECK(signal.pulse());
    const auto burst=signal.wait_until(first.generation,Clock::now()+1s);
    CHECK(burst.reason==Wake::ready && burst.generation==5);
    const auto again=signal.wait_until(first.generation,Clock::now()+1s);
    CHECK(again.reason==Wake::ready && again.generation==5);
    const auto consumed=signal.wait_until(5,Clock::now());
    CHECK(consumed.reason==Wake::timeout && consumed.generation==5);
    CHECK(signal.pulse());
    const auto next=signal.wait_until(5,Clock::now()+1s);
    CHECK(next.reason==Wake::ready && next.generation==6);
    // An old OS event can still be signalled even after reading generation 6.
    // It must not turn an unchanged generation into a false ready result.
    const auto quiet=Clock::now()+2ms;
    CHECK(signal.wait_until(6,quiet).reason==Wake::timeout && Clock::now()>=quiet);
    CHECK(signal.wait_until(7,Clock::now()+1s).reason==Wake::failed);
}

void terminal(bool fault) {
    WorkerSignal s;
    CHECK(s.pulse() && s.pulse());
    CHECK(fault?s.fail():s.cancel());
    CHECK(!s.pulse() && !s.cancel() && !s.fail());
    // Both an outstanding generation and an up-to-date observer see closure.
    for (std::uint64_t seen:{0u,2u}) {
        const auto r=s.wait_until(seen,Clock::now()+1s);
        CHECK(r.reason==(fault?Wake::failed:Wake::cancelled));
        CHECK(r.generation==2);
    }
}

void handoff() {
    WorkerSignal data,ack;
    constexpr std::uint64_t rounds=32;
    const auto deadline=Clock::now()+8s;
    auto reader=std::async(std::launch::async,[&] {
        for (std::uint64_t i=0;i<rounds;++i) {
            const auto r=data.wait_until(i,deadline);
            CHECK(r.reason==Wake::ready && r.generation==i+1);
            CHECK(ack.pulse());
        }
    });
    for (std::uint64_t i=0;i<rounds;++i) {
        CHECK(data.pulse());
        const auto r=ack.wait_until(i,deadline);
        CHECK(r.reason==Wake::ready && r.generation==i+1);
    }
    reader.get();
    // A missing notification can still pass the predicate when the timer
    // expires. Detect that case without imposing a per-event latency target.
    CHECK(Clock::now()<deadline);
}

void revoke_then_wake(bool fault) {
    WorkerSignal s;
    WorkerInbox<rove::Temperature,8,2> box(Grant{1,rove::max_time,rove::max_time,true,false});
    CHECK(box.offer({1,box.now(),20,0.04})==Offer::accepted);
    CHECK(s.pulse());
    std::promise<void> armed;
    auto start=armed.get_future();
    auto reader=std::async(std::launch::async,[&] {
        const auto deadline=Clock::now()+8s;
        armed.set_value();
        const auto r=s.wait_until(1,deadline);
        CHECK(Clock::now()<deadline);
        CHECK(r.generation==1 && r.reason==(fault?Wake::failed:Wake::cancelled));
        // Signal state is not authority. The inbox had an unread observation.
        const auto live=box.read();
        const auto old=box.recover(1);
        CHECK(live.code==Code::denied && !live.value && old.code==Code::denied && !old.value);
        CHECK(!box.fresh(1));
    });
    CHECK(start.wait_for(8s)==std::future_status::ready);
    CHECK(box.cancel());
    CHECK(fault?s.fail():s.cancel());
    reader.get();
    CHECK(!s.pulse() && box.offer({2,box.now(),21,0.04})==Offer::closed);
}

void competing_stops() {
    WorkerSignal s;
    std::promise<void> start;
    auto gate=start.get_future().share();
    auto closer=std::async(std::launch::async,[&s,gate] {
        CHECK(gate.wait_for(8s)==std::future_status::ready);
        return s.cancel();
    });
    start.set_value();
    const bool failed=s.fail();
    const bool cancelled=closer.get();
    CHECK(cancelled!=failed);
    const auto r=s.wait_until(0,Clock::now()+1s);
    CHECK(r.reason==(failed?Wake::failed:Wake::cancelled));
    CHECK(!s.pulse());
}
}

int main() {
    metadata();
    terminal(false);
    terminal(true);
    handoff();
    revoke_then_wake(false);
    revoke_then_wake(true);
    competing_stops();
    std::cout<<"Wake edges passed\n";
}
