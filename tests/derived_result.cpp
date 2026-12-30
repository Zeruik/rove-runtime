// SPDX-License-Identifier: MIT
#include <rove/derived_result.hpp>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace rove::derived::v1;
void check(bool ok,int line) {
    if (!ok) throw std::logic_error("result regression line "+std::to_string(line));
}
#define CHECK(...) check((__VA_ARGS__), __LINE__)

// Ordinary lazy two-edge DAG. Both caches use the same contract index, retention,
// access checks, attempts and arithmetic. Only dependency validation varies.
struct Lazy {
    void changed(Tick) {}
    bool superseded(const Record& r,const Sources& current,detail::Counts& counts) const {
        for (unsigned i=0;i<current.size();++i) {
            ++counts.checks;
            if (current[i].sample.sequence!=r.dependencies[i].sample.sequence) return true;
        }
        return false;
    }
};
using Reference=detail::Bank<Lazy>;
const char* name(Status s) {
    constexpr const char* labels[]={"valid","expired","superseded","unknown","denied",
                                   "incompatible","pending","busy","full"};
    return labels[static_cast<unsigned>(s)];
}
struct Report {
    std::string rows;
    detail::Counts counts;
    unsigned history=0;
};
template<class Cache> Report scenario() {
    Cache c(42);
    Report report;
    auto expect=[&](const char* event,Reply reply,Status expected,Tick id=0) {
        CHECK(reply.status==expected && bool(reply.current)==(expected==Status::valid));
        CHECK(bool(reply.attempt)==(expected==Status::pending));
        CHECK(!reply.current || (reply.current->id.session==42 && reply.current->id.serial==id));
        report.rows+="{\"event\":\""+std::string(event)+"\",\"status\":\""+name(expected)+"\"";
        if (reply.attempt) report.rows+=",\"attempt\":"+std::to_string(reply.attempt->serial);
        if (reply.current) {
            const auto& r=*reply.current;
            report.rows+=",\"result\":"+std::to_string(r.id.serial)+",\"by\":"+
                std::to_string(r.producer.serial)+",\"minor\":"+std::to_string(r.api.minor)+
                ",\"inputs\":["+std::to_string(r.dependencies[0].sample.sequence)+","+
                std::to_string(r.dependencies[1].sample.sequence)+"],\"produced\":"+
                std::to_string(r.produced)+",\"until\":"+std::to_string(r.until)+
                ",\"mean_mc\":"+std::to_string(r.mean_mc);
        }
        report.rows+="}\n";
        return reply;
    };
    auto history=[&](Permit p,Version id,Status state,int mc) {
        auto h=c.history(p,id).value();
        CHECK(h.validity==state && h.record.id.serial==id.serial && h.record.mean_mc==mc);
        ++report.history;
        report.rows+="{\"history\":"+std::to_string(id.serial)+",\"validity\":\""+
                     name(state)+"\",\"mean_mc\":"+std::to_string(mc)+"}\n";
    };
    const Policy regular{mean(),100,true};
    auto a=c.configure(1,Policy{mean(),6,false}).value();
    auto b=c.configure(2,regular).value();
    CHECK(c.ingest(1,{{1,0,21001},30}));
    expect("missing-input",c.request(a),Status::unknown);
    CHECK(c.ingest(2,{{1,0,22000},20}));
    auto lost=expect("open",c.request(a),Status::pending).attempt.value();
    expect("busy",c.request(b),Status::busy);
    CHECK(c.abandon(lost) && !c.abandon(lost));
    expect("abandoned",c.finish(lost),Status::unknown);
    expect("no-inferred-record",c.read(b,{42,1}),Status::unknown);
    CHECK(!c.retained() && !c.metrics().calculations);
    auto job=expect("explicit-request",c.request(a),Status::pending).attempt.value();
    CHECK(c.advance(2));
    expect("wrong-session",c.finish({41,job.serial}),Status::unknown);
    auto first=expect("computed",c.finish(job),Status::valid,1).current.value();
    CHECK(first.mean_mc==21500 && first.producer.serial==2 && first.produced==2 && first.until==20);
    expect("duplicate-finish",c.finish(job),Status::unknown);
    auto copy=expect("shared",c.request(b),Status::valid,1).current.value();
    CHECK(copy.producer.serial==first.producer.serial && !c.history(a,first.id));
    copy.dependencies[0].sample.value=0;
    copy.mean_mc=0;
    CHECK(c.advance(6) && !c.advance(5));
    expect("reader-a-expired",c.read(a,first.id),Status::expired);
    auto live=expect("reader-b-still-valid",c.read(b,first.id),Status::valid,1).current.value();
    CHECK(live.mean_mc==21500 && live.dependencies[0].sample.value==21001);
    auto wrong=regular;
    wrong.api.output.unit=cap::Unit::celsius;
    CHECK(!c.configure(2,wrong));
    wrong=regular; ++wrong.api.adapter;
    CHECK(!c.configure(2,wrong));
    wrong=regular; ++wrong.api.input.schema;
    CHECK(!c.configure(2,wrong));
    auto alt=c.configure(1,Policy{mean(1),100,true}).value();
    expect("strict-contract",c.read(alt,first.id),Status::incompatible);
    CHECK(!c.history(alt,first.id));
    auto separate=expect("separate-request",c.request(alt),Status::pending).attempt.value();
    auto second=expect("same-value-other-contract",c.finish(separate),Status::valid,2).current.value();
    CHECK(second.mean_mc==first.mean_mc && second.api.minor==1);
    CHECK(c.configure(1,{}).has_value());
    expect("revoked",c.read(alt,second.id),Status::denied);
    CHECK(!c.history(alt,second.id));
    expect("reader-b-unaffected",c.request(b),Status::valid,1);
    CHECK(!c.ingest(2,{{1,6,999},20}) && !c.ingest(2,{{2,7,999},20}));
    CHECK(c.ingest(2,{{2,6,22000},20}));
    expect("equal-value-new-sequence",c.read(b,first.id),Status::superseded);
    history(b,first.id,Status::superseded,21500);
    auto stale=expect("compute-start",c.request(b),Status::pending).attempt.value();
    CHECK(c.ingest(1,{{2,6,23000},30}));
    expect("changed-during-attempt",c.finish(stale),Status::superseded);
    CHECK(c.retained()==2);
    a=c.configure(1,regular).value();
    auto denied=c.request(a).attempt.value();
    a=c.configure(1,regular).value();
    expect("regrant-during-attempt",c.finish(denied),Status::denied);
    auto ready=c.request(b).attempt.value();
    auto third=expect("replacement",c.finish(ready),Status::valid,3).current.value();
    CHECK(third.mean_mc==22500 && third.until==20);
    CHECK(c.advance(20));
    expect("exclusive-expiry",c.read(a,third.id),Status::expired);
    expect("no-expired-compute",c.request(b),Status::expired);
    history(a,third.id,Status::expired,22500);
    CHECK(c.ingest(2,{{3,20,24000},50}));
    auto late=c.request(b).attempt.value();
    CHECK(c.advance(30));
    expect("input-expired-in-flight",c.finish(late),Status::expired);
    CHECK(c.ingest(1,{{3,30,23000},50}));
    auto last=c.request(b).attempt.value();
    auto fourth=expect("fourth",c.finish(last),Status::valid,4).current.value();
    CHECK(fourth.mean_mc==23500);
    expect("hit-at-capacity",c.request(a),Status::valid,4);
    CHECK(c.ingest(1,{{4,30,23000},50}));
    expect("retain-no-eviction",c.request(a),Status::full);
    expect("foreign-id",c.read(a,{41,1}),Status::unknown);
    CHECK(!c.history(a,{41,1}) && c.retained()==4);
    history(b,first.id,Status::superseded,21500);
    history(b,fourth.id,Status::superseded,23500);
    report.counts=c.metrics();
    CHECK(report.counts.calculations==4 && report.counts.hits==3);
    return report;
}

// One short, fully retained session per iteration. Include ingestion, invalidation,
// permission checks, two current reads, stale refusal and a historical lookup.
template<class Cache> Tick cycle(Tick i) {
    Cache c(i);
    auto a=c.configure(1,Policy{mean(),80,true}).value();
    auto b=c.configure(2,Policy{mean(),70,false}).value();
    CHECK(c.ingest(1,{{1,0,20000+int(i%32)},60}) && c.ingest(2,{{1,0,21000},50}));
    auto result=c.finish(c.request(a).attempt.value()).current.value();
    auto hit=c.request(b).current.value();
    CHECK(c.advance(5) && c.read(b,hit.id).current && c.ingest(2,{{2,5,21500},55}));
    CHECK(c.read(a,result.id).status==Status::superseded);
    auto old=c.history(a,result.id).value();
    auto next=c.finish(c.request(b).attempt.value()).current.value();
    CHECK(old.record.mean_mc==hit.mean_mc && next.mean_mc==hit.mean_mc+250);
    return old.record.mean_mc+next.mean_mc;
}
template<class Cache> Tick batch(int round,const char* mode) {
    Tick sum=0;
    auto t=std::chrono::steady_clock::now();
    for (Tick i=1;i<=1024;++i) sum+=cycle<Cache>(i);
    auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now()-t).count();
    std::cout<<"{\"mode\":\""<<mode<<"\",\"round\":"<<round
             <<",\"cycles\":1024,\"ns\":"<<ns<<",\"checksum\":"<<sum<<"}\n";
    return sum;
}
} // namespace
int main() {
    auto ref=scenario<Reference>(), got=scenario<Store>();
    CHECK(got.rows==ref.rows && got.history==ref.history && got.counts.changes==ref.counts.changes);
    std::cout<<got.rows<<"{\"equal_trace\":true,\"computations_each\":"<<got.counts.calculations
             <<",\"shared_hits_each\":"<<got.counts.hits<<",\"history_each\":"<<got.history
             <<",\"source_updates_each\":"<<got.counts.changes
             <<",\"prefix_checks\":"<<got.counts.checks<<",\"lazy_checks\":"<<ref.counts.checks
             <<",\"prefix_bytes\":"<<sizeof(Store)<<",\"lazy_bytes\":"<<sizeof(Reference)
             <<",\"record_bytes\":"<<sizeof(Record)<<"}\n";
    for (int i=0;i<6;++i) {
        auto x=i%2 ? batch<Store>(i,"prefix") : batch<Reference>(i,"lazy");
        auto y=i%2 ? batch<Reference>(i,"lazy") : batch<Store>(i,"prefix");
        CHECK(x==y);
    }
}
