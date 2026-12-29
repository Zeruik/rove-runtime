// SPDX-License-Identifier: MIT
#include <rove/worker.hpp>
#include <future>
#include <iostream>

int main() {
    using namespace rove::delivery::v1;
    WorkerInbox<rove::Temperature,8,2> inbox({1,1000000000,rove::max_time,true,false});
    // Synthetic recorder values. Keep the recorder even if an offer returns busy.
    for (Time seq=1; seq<=3; ++seq) {
        const rove::Temperature observed{seq,inbox.now(),20.0+seq*0.25,0.04};
        if (inbox.offer(observed)!=Offer::accepted) return 1;
    }
    auto screen=std::async(std::launch::async,[&] {
        auto current=inbox.read();
        if (current.code!=Code::live || !inbox.fresh(current.sequence)) return false;
        std::cout<<"live C "<<current.value->celsius<<" skipped "<<current.skipped<<"\n";
        auto earlier=inbox.recover(1);
        if (earlier.code!=Code::history) return false;
        std::cout<<"history only C "<<earlier.value->celsius<<"\n";
        return current.sequence==3 && current.skipped==2;
    });
    if (!screen.get() || !inbox.cancel() || inbox.read().code!=Code::denied) return 2;
    std::cout<<"revoked\n";
}
