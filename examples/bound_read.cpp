// SPDX-License-Identifier: MIT
// A local teaching example, one store and directory, synthetic nanoseconds.
#include <rove/mean_contract.hpp>
#include <iostream>
#include <stdexcept>

namespace c = rove::capability::v1;
namespace d = rove::derived::v1;
namespace k = rove::contract::v1;

namespace {
void check(bool ok) {
    if (!ok) throw std::logic_error("bound read invariant");
}

// Keep the original selection alongside the completed record. A new match
// cannot tell us who produced a cache entry. Never replace the saved binding.
struct Saved {
    c::Binding selection;
    d::Record record;
};

k::Decision inspect_saved(d::Store& store, c::Directory& dir, d::Permit reader,
                          const Saved& saved, c::Request request,
                          c::Binding proposed, d::Tick now) {
    const auto& original = saved.selection;
    if (proposed.session != original.session || proposed.node != original.node ||
        proposed.capability != original.capability || proposed.revision != original.revision)
        return k::Decision::unknown;
    return k::inspect(store,dir,reader,
        {k::Use::current,saved.record.id,request,original,saved.record},now).decision;
}
}

int main() try {
    c::Directory dir(42);
    d::Store store(42);
    const auto api = d::mean();
    const auto reader = store.configure(1,d::Policy{api,100,true}).value();
    c::Node node{1,c::statistics,c::offline,c::Platform::linux,rove::State::active,
                 100,{2,128},{1,64}};
    node.offers[0] = c::Capability{1,api,{1,64},2,true};
    check(dir.replace(1,0,node)==c::Change::ok);
    check(store.ingest(1,{{1,0,21000},90}) && store.ingest(2,{{1,0,22000},90}));
    c::Request q{api,c::statistics,c::offline,c::Platform::any,{1,63},30};
    check(dir.select(q).reason==c::Reason::resources && store.metrics().calculations==0);
    std::cout << "budget=63 refused calculations=0\n";
    q.budget.kib=64;
    auto compute = [&](c::Binding key,d::Tick finish) {
        check(dir.eligible(key,q));
        auto id=store.request(reader).attempt.value();
        check(dir.advance(finish) && store.advance(finish) && dir.eligible(key,q));
        auto r=store.finish(id).current.value();
        check(r.producer.session==id.session && r.producer.serial==id.serial);
        return Saved{key,r};
    };
    auto first=compute(dir.select(q).binding.value(),2);
    check(first.record.mean_mc==21500 && first.record.id.serial==1);
    check(inspect_saved(store,dir,reader,first,q,first.selection,2)==k::Decision::current);
    std::cout << "budget=64 mean_mC=" << first.record.mean_mc << " current\n";

    check(dir.replace(1,1,node)==c::Change::ok);
    auto next=dir.select(q).binding.value();
    auto cached=store.request(reader).current.value();
    check(cached.id.serial==first.record.id.serial && cached.mean_mc==first.record.mean_mc);
    check(inspect_saved(store,dir,reader,first,q,first.selection,3)==k::Decision::reject);
    check(inspect_saved(store,dir,reader,first,q,next,3)==k::Decision::unknown);
    std::cout << "replacement cached=" << cached.mean_mc
              << " old_binding=reject new_binding_only=unknown\n";

    // Explicit new observation and new request. Same value, different identity.
    check(store.ingest(2,{{2,3,22000},90}));
    auto second=compute(next,5);
    check(second.record.mean_mc==first.record.mean_mc && second.record.id.serial==2);
    auto wrong=second.record;
    wrong.producer=first.record.producer;
    check(k::inspect(store,dir,reader,{k::Use::current,second.record.id,q,next,wrong},5)
          .decision==k::Decision::reject);
    check(inspect_saved(store,dir,reader,second,q,next,5)==k::Decision::current);
    std::cout << "new_inputs mean_mC=" << second.record.mean_mc
              << " previous_attempt=reject current=" << second.record.id.serial << "\n";
    check(inspect_saved(store,dir,reader,second,q,next,30)==k::Decision::reject);
    check(k::inspect(store,dir,reader,{k::Use::history,first.record.id,q,{},first.record},30)
          .decision==k::Decision::historical);
    check(store.metrics().calculations==2);
    std::cout << "deadline current=reject history=" << first.record.id.serial
              << " calculations=" << store.metrics().calculations << "\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
