// SPDX-License-Identifier: MIT
// Local teaching example. All timestamps are synthetic nanoseconds.
#include <rove/mean_contract.hpp>
#include <iostream>
#include <stdexcept>

namespace c = rove::capability::v1;
namespace d = rove::derived::v1;
namespace k = rove::contract::v1;

void require(bool ok, const char* step) {
    if (!ok) throw std::logic_error(step);
}

int main() try {
    // Ordinary baseline: deliver every accepted sample to two active readers.
    rove::TypedRuntime<d::Sample> bus;
    auto writer = bus.add_node("/lab/room");
    auto a = bus.add_node("/lab/panel");
    auto b = bus.add_node("/lab/reviewer");
    auto left = bus.advertise(writer,"/lab/left");
    auto right = bus.advertise(writer,"/lab/right");
    auto subscribe = [&](rove::Id node, const char* topic) {
        return bus.subscribe(node,topic,1,rove::Overflow::reject);
    };
    auto al = subscribe(a,"/lab/left"), ar = subscribe(a,"/lab/right");
    auto bl = subscribe(b,"/lab/left"), br = subscribe(b,"/lab/right");
    for (auto node : {writer,a,b}) bus.transition(node,rove::State::active);

    // Feed exactly the same inputs to the optional in-memory result store.
    d::Store store(42);
    c::Directory directory(42);
    constexpr d::Tick ms = 1000000;
    auto observe = [&](unsigned slot, d::Sample sample) {
        bool first = slot == 1;
        require(bus.publish(first ? left : right,sample)==rove::Result::accepted,"publish");
        for (auto inbox : {first ? al : ar, first ? bl : br}) {
            auto v = bus.take(inbox);
            require(v && v->sequence==sample.sequence && v->value==sample.value &&
                    v->stamp_ns==sample.stamp_ns,"ordinary read");
        }
        require(store.ingest(slot,{sample,20*ms}),"observe");
        std::cout << "sample slot=" << slot << " sequence=" << sample.sequence
                  << " mC=" << sample.value << " ordinary=A,B\n";
    };
    auto panel = store.configure(1,d::Policy{d::mean(),6*ms,false}).value();
    auto reviewer = store.configure(2,d::Policy{d::mean(),30*ms,true}).value();
    observe(1,{1,0,21000});
    observe(2,{1,0,22000});

    // Synthetic offer, not a probe of the host. Leave one slot and 32 KiB free.
    c::Node offer{1,c::environment,c::offline,c::Platform::linux,rove::State::active,
                  40*ms,{2,96},{1,32}};
    offer.offers[0] = c::Capability{1,d::mean(),{1,64},2*ms,true};
    require(directory.replace(1,0,offer)==c::Change::ok,"declare");
    const c::Request small{d::mean(),c::environment,c::offline,c::Platform::any,{1,63},15*ms};
    auto denied = directory.select(small);
    require(denied.reason==c::Reason::resources && !denied.binding &&
            !store.retained() && !store.metrics().calculations,"budget");
    std::cout << "budget_kib=63 refused=resources ordinary=available\n";

    // A separate, explicit request. Matching alone starts no work.
    auto request = small;
    request.budget.kib = 64;
    auto binding = directory.select(request).binding.value();
    auto attempt = store.request(panel).attempt.value();
    require(store.advance(2*ms) && directory.advance(2*ms) &&
            directory.eligible(binding,request),"finish eligibility");
    auto result = store.finish(attempt).current.value();
    require(result.mean_mc==21500 && result.id.serial==1,"mean");
    auto shared = store.request(reviewer).current.value();
    require(shared.id.serial==result.id.serial && shared.id.session==result.id.session &&
            shared.mean_mc==result.mean_mc && store.metrics().calculations==1 &&
            store.metrics().hits==1,"reuse");

    // Check current eligibility on every use. An inspection never recomputes.
    const k::Claim claim{k::Use::current,result.id,request,binding,result};
    auto check = [&](d::Permit reader, const k::Claim& query, unsigned time) {
        return k::inspect(store,directory,reader,query,time*ms);
    };
    require(check(panel,claim,2).decision==k::Decision::current &&
            check(reviewer,claim,2).decision==k::Decision::current,"first use");
    std::cout << "ms=2 result=1 mean_mC=" << result.mean_mc
              << " A=current B=current calculations=" << store.metrics().calculations << "\n";
    auto missing = claim;
    missing.binding.reset();
    auto wrong = claim;
    ++wrong.candidate->mean_mc;
    require(check(reviewer,missing,2).decision==k::Decision::unknown &&
            check(reviewer,wrong,2).decision==k::Decision::reject,"evidence");
    std::cout << "missing_binding=unknown changed_output=reject\n";
    auto expired = check(panel,claim,6);
    require(expired.decision==k::Decision::reject && expired.observed==d::Status::expired &&
            check(reviewer,claim,6).decision==k::Decision::current,"reader expiry");
    std::cout << "ms=6 A=expired B=current\n";

    require(store.advance(7*ms),"advance");
    observe(2,{2,7*ms,22000});  // Same value, new observation.
    auto stale = check(reviewer,claim,7);
    auto history = claim;
    history.use = k::Use::history;
    history.binding.reset();
    require(stale.decision==k::Decision::reject && stale.observed==d::Status::superseded &&
            check(reviewer,history,7).decision==k::Decision::historical &&
            !store.history(panel,result.id) && store.metrics().calculations==1,"history");
    std::cout << "ms=7 result=1 B=superseded B_history=historical calculations="
              << store.metrics().calculations << "\n";
} catch (const std::exception& error) {
    std::cerr << "Stopped: " << error.what() << "\n";
    return 1;
}
