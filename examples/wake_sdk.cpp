// SPDX-License-Identifier: MIT
#include <rove/worker.hpp>
#include <rove/wake.hpp>
#include <future>
#include <iostream>

int main() {
    using namespace rove::delivery::v1;
    using Clock=std::chrono::steady_clock;
    WorkerInbox<rove::Temperature,8,4> room({1,1000000000,rove::max_time,false,false});
    WorkerSignal changed;
    auto display=std::async(std::launch::async,[&] {
        auto notice=changed.wait_until(0,Clock::now()+std::chrono::seconds(3));
        if(notice.reason!=Wake::ready) return false;
        auto sample=room.read();
        if(sample.code!=Code::live || !room.fresh(sample.sequence)) return false;
        std::cout<<"latest C "<<sample.value->celsius<<" skipped "<<sample.skipped<<"\n";
        return sample.sequence==2 && sample.skipped==1;
    });
    // A single pulse covers the batch. A real recorder stays upstream.
    if(room.offer({1,room.now(),21,0.04})!=Offer::accepted ||
       room.offer({2,room.now(),22,0.04})!=Offer::accepted || !changed.pulse()) {
        room.cancel();
        changed.fail();
        return 1;
    }
    const bool ok=display.get();
    room.cancel();
    changed.cancel();
    return ok?0:2;
}
