// SPDX-License-Identifier: MIT
#include <rove/display_lease.hpp>
#include <rove/worker.hpp>
#include <rove/wake.hpp>
#include <iostream>

int main() {
    using namespace rove::delivery::v1;
    using T=rove::Temperature;
    using Clock=std::chrono::steady_clock;
    const auto origin=Clock::now();
    constexpr Time age=45000000;
    WorkerInbox<T,8,1> inbox({1,age,rove::max_time,true,false},origin);
    DisplayLease<T> screen(age);
    WorkerSignal notice;
    if(inbox.offer({1,inbox.now(),22,0.04})!=Offer::accepted) return 1;
    const auto sample=inbox.read();
    if(screen.present(sample,inbox.now())!=Paint::shown) return 2;
    const auto deadline=screen.deadline();
    // No new producer pulse. The renderer waits only as long as the value lives.
    auto event=notice.wait_until(0,origin+std::chrono::nanoseconds(deadline));
    const auto ack=inbox.now();
    if(event.reason!=Wake::timeout || screen.advance(ack)!=Paint::expired) return 3;
    const auto cleared=inbox.now();
    if(screen.current(cleared)) return 4;
    const auto old=inbox.recover(1);
    if(old.code!=Code::history || screen.present(old,inbox.now())!=Paint::refused) return 5;
    std::cout<<"unavailable deadline_ns="<<deadline<<" ack_ns="<<ack
             <<" cleared_ns="<<cleared<<" late_ns="<<cleared-deadline<<"\n";
    inbox.cancel();
    notice.cancel();
    screen.revoke();
    return 0;
}
