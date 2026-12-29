// SPDX-License-Identifier: MIT
#include <rove/delivery.hpp>
#include <iostream>

int main() {
    using namespace rove::delivery::v1;
    Channel<rove::Temperature,2,8> room;
    auto screen=room.subscribe({1,18,100,false,false},0);
    auto review=room.subscribe({1,45,100,true,false},0);
    if(!screen || !review || !room.publish({1,0,21.5,0.04},0)) return 1;
    auto first=room.read(screen,1);
    if(first.code!=Code::live || !first.value) return 2;
    std::cout<<"live C "<<first.value->celsius<<"\n";
    if(room.fresh(screen,first.sequence,19)) return 3;
    std::cout<<"clear expired display\n";
    if(!room.publish({2,20,22.0,0.04},20)) return 4;
    auto latest=room.read(review,21);
    if(latest.code!=Code::live || latest.skipped!=1) return 5;
    auto old=room.recover(review,1,22);
    if(old.code!=Code::history || !old.value) return 6;
    std::cout<<"history only C "<<old.value->celsius<<"\n";
    if(!room.cancel(review) || room.recover(review,1,23).code!=Code::denied) return 7;
    return 0;
}
