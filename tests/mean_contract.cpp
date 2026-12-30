// SPDX-License-Identifier: MIT
#include <rove/mean_contract.hpp>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <tuple>

namespace {
using namespace rove::contract::v1;
using Tick=d::Tick;
using Outcome=Decision;
void require(bool ok,int line) {
    if (!ok) throw std::logic_error("mean contract line "+std::to_string(line));
}
#define CHECK(...) require((__VA_ARGS__),__LINE__)

// Conventional explicit checks on the same observed facts. No contract predicates.
auto api(const c::Contract& a) {
    return std::make_tuple(a.function,a.major,a.minor,a.adapter,
        a.input.shape,a.input.unit,a.input.schema,a.output.shape,a.output.unit,a.output.schema);
}
auto source(const d::Input& x) {
    return std::make_tuple(x.sample.sequence,x.sample.stamp_ns,x.sample.value,x.until);
}
auto fields(const d::Record& r) {
    return std::make_tuple(r.id.session,r.id.serial,r.producer.session,r.producer.serial,
        api(r.api),source(r.dependencies[0]),source(r.dependencies[1]),r.produced,r.until,r.mean_mc);
}
Report ordinary(const Claim& q,const detail::Observation& o) {
    constexpr auto yes=Check::pass,no=Check::fail,na=Check::unknown;
    Check pre=na,post=na,identity=na,eligible=na;
    if (q.candidate) {
        const auto& r=*q.candidate;
        auto input=[&](d::Input x) {
            return x.sample.sequence>0 && x.sample.sequence<=rove::max_sequence &&
                   x.sample.value>=-273150 && x.sample.value<=100000 &&
                   x.sample.stamp_ns<=r.produced && x.until>r.produced && x.until<=rove::max_time;
        };
        const auto& a=r.api;
        pre=api(a)==api(q.request.api) && a.function==c::Function::mean &&
            a.major==1 && a.minor<=1 && a.adapter==1 && a.input.shape==c::Shape::series &&
            a.output.shape==c::Shape::scalar && a.input.unit==c::Unit::milli_c &&
            a.output.unit==c::Unit::milli_c && a.input.schema==1 && a.output.schema==1 &&
            input(r.dependencies[0]) && input(r.dependencies[1]) ? yes:no;
        if (pre==yes) {
            auto x=r.dependencies[0],y=r.dependencies[1];
            post=(std::int64_t(x.sample.value)+y.sample.value)/2==r.mean_mc &&
                 (x.until<y.until?x.until:y.until)==r.until ? yes:no;
        }
        if (!q.expected.session || !q.expected.serial || r.id.session!=q.expected.session ||
            r.id.serial!=q.expected.serial || !r.producer.serial ||
            r.producer.session!=q.expected.session) identity=no;
        else if (o.witness) identity=fields(r)==fields(*o.witness) && r.id.session &&
            r.id.session==q.expected.session && r.id.serial && r.id.serial==q.expected.serial &&
            r.producer.session==r.id.session && r.producer.serial ? yes:no;
    }
    switch (q.use) {
    case Use::history:
        if (o.tick && o.witness) eligible=*o.tick>=o.witness->produced ? yes:no;
        break;
    case Use::current:
        if (o.eligible==false || (o.status!=d::Status::valid && o.status!=d::Status::unknown))
            eligible=no;
        else if (o.eligible==true && o.status==d::Status::valid && o.witness && o.tick)
            eligible=*o.tick>=o.witness->produced && o.witness->until>*o.tick ? yes:no;
        break;
    default: eligible=no;
    }
    const std::array<Check,4> checks{pre,post,identity,eligible};
    auto has=[&](Check v){ return std::find(checks.begin(),checks.end(),v)!=checks.end(); };
    auto decision=has(no)?Outcome::reject:has(na)?Outcome::unknown:
                  q.use==Use::current?Outcome::current:Outcome::historical;
    return {pre,post,identity,eligible,o.status,decision};
}
auto signature(Report r) {
    return std::make_tuple(r.pre,r.post,r.identity,r.eligibility,r.observed,r.decision);
}
struct Room {
    d::Store store{37};
    c::Directory dir{24};
    c::Node node{1,c::environment,c::offline,c::Platform::linux,rove::State::active,
                 80,{2,96},{1,32}};
    d::Permit reader;
    Claim original{};
    Room() {
        node.offers[0]=c::Capability{5,d::mean(1),{1,64},3,true};
        CHECK(dir.replace(1,0,node)==c::Change::ok);
        c::Request q{d::mean(),c::environment,c::offline,c::Platform::any,{1,64},70};
        auto binding=dir.select(q).binding.value();
        reader=store.configure(1,d::Policy{d::mean(),90,true}).value();
        CHECK(store.ingest(1,{{1,0,21001},40}) && store.ingest(2,{{1,0,22000},50}));
        auto job=store.request(reader).attempt.value();
        CHECK(store.advance(2));
        auto record=store.finish(job).current.value();
        original={Use::current,record.id,q,binding,record};
    }
};
const char* mark(Check v) {
    return v==Check::pass?"pass":v==Check::fail?"fail":"unknown";
}
const char* result(Decision v) {
    constexpr const char* names[]={"unknown","reject","current","historical"};
    return names[static_cast<unsigned>(v)];
}
const char* observed(d::Status s) {
    constexpr const char* names[]={"valid","expired","superseded","unknown","denied",
                                  "incompatible","pending","busy","full"};
    return names[static_cast<unsigned>(s)];
}
void cases() {
    Room r;
    auto probe=[&](const char* event,Claim q,Outcome expected,std::optional<Tick> tick=2) {
        auto reference=ordinary(q,detail::observe(r.store,r.dir,r.reader,q,tick));
        auto x=inspect(r.store,r.dir,r.reader,q,tick);
        CHECK(signature(x)==signature(reference) && x.decision==expected);
        std::cout<<"{\"case\":\""<<event<<"\",\"pre\":\""<<mark(x.pre)<<"\",\"post\":\""
                 <<mark(x.post)<<"\",\"identity\":\""<<mark(x.identity)<<"\",\"eligible\":\""
                 <<mark(x.eligibility)<<"\",\"store\":\""<<observed(x.observed)
                 <<"\",\"both\":\""<<result(x.decision)<<"\"}\n";
        return x;
    };
    constexpr auto reject=Outcome::reject,unknown=Outcome::unknown;
    const auto initial=r.original;
    probe("compatible-offer",initial,Outcome::current);
    auto q=initial;
    q.candidate->dependencies[0].sample.value=-273151;
    CHECK(probe("outside-scalar-domain",q,reject).post==Check::unknown);
    q=initial; q.candidate->dependencies[1].sample.stamp_ns=3;
    CHECK(probe("future-input",q,reject).pre==Check::fail);
    q=initial; q.candidate->api.minor=1;
    CHECK(probe("wrong-result-minor",q,reject).pre==Check::fail);
    q=initial; q.candidate->api.output.unit=c::Unit::celsius;
    CHECK(probe("wrong-unit",q,reject).pre==Check::fail);
    q=initial; ++q.candidate->mean_mc;
    CHECK(probe("rounded-instead-of-truncated",q,reject).post==Check::fail);
    q=initial; ++q.candidate->until;
    CHECK(probe("extended-expiry",q,reject).post==Check::fail);
    q=initial; ++q.candidate->dependencies[0].sample.value;
    --q.candidate->dependencies[1].sample.value;
    auto balanced=probe("same-mean-altered-inputs",q,reject);
    CHECK(balanced.post==Check::pass && balanced.identity==Check::fail);
    q=initial; ++q.candidate->producer.serial;
    CHECK(probe("different-attempt",q,reject).identity==Check::fail);
    q=initial; q.request.budget.kib=63;
    CHECK(probe("one-kib-short",q,reject).eligibility==Check::fail);
    q=initial; q.binding.reset();
    probe("no-binding",q,unknown);
    q=initial; q.candidate.reset();
    probe("no-output",q,unknown);
    q=initial; q.candidate->id.serial=q.expected.serial=4;
    probe("no-independent-record",q,unknown);
    q.candidate->id.serial=1;
    CHECK(probe("known-id-conflict-no-witness",q,reject).identity==Check::fail);
    probe("no-clock",initial,unknown,{});
    probe("regressing-clock",initial,unknown,1);
    CHECK(r.dir.replace(1,1,r.node)==c::Change::ok);
    CHECK(probe("stale-binding",initial,reject).eligibility==Check::fail);
    q=initial; q.binding=r.dir.select(q.request).binding.value();
    probe("explicit-reselection",q,Outcome::current);
    CHECK(r.store.ingest(1,{{2,2,21001},40}));
    CHECK(probe("new-sequence-same-value",q,reject).observed==d::Status::superseded);
    q.use=Use::history; q.binding.reset();
    probe("old-id-history-only",q,Outcome::historical);
    CHECK(r.store.ingest(1,{{3,2,-101},40}) && r.store.ingest(2,{{2,2,-100},50}));
    auto job=r.store.request(r.reader).attempt.value();
    q.candidate=r.store.finish(job).current.value();
    CHECK(q.candidate->mean_mc==-100);
    q.expected=q.candidate->id;
    q.binding=r.dir.select(q.request).binding.value();
    q.use=Use::current;
    probe("negative-odd",q,Outcome::current);
    CHECK(probe("exclusive-expiry",q,reject,40).observed==d::Status::expired);
    q.use=Use::history;
    probe("expired-history-only",q,Outcome::historical,40);
    CHECK(r.store.configure(1,{}).has_value());
    probe("history-without-witness",q,unknown,40);
    q.use=Use::current;
    CHECK(probe("revoked",q,reject,40).observed==d::Status::denied);
    CHECK(r.store.retained()==2 && r.store.metrics().calculations==2);
}

// Arithmetic-only differential check. Deliberately no store witness.
void finite() {
    Room r;
    auto q=r.original;
    constexpr int values[]={-273150,-3,-2,-1,0,1,2,3,100000};
    unsigned checked=0;
    for (int a:values) for (int b:values) for (int error:{-1,0,1}) {
        auto& v=*q.candidate;
        v.dependencies[0].sample.value=a;
        v.dependencies[1].sample.value=b;
        v.mean_mc=(a+b)/2+error;
        auto x=detail::evaluate(q,{});
        CHECK(signature(x)==signature(ordinary(q,{})));
        CHECK(x.decision==(error?Outcome::reject:Outcome::unknown));
        ++checked;
    }
    std::cout<<"{\"finite\":"<<checked<<",\"claim_bytes\":"<<sizeof(Claim)
             <<",\"report_bytes\":"<<sizeof(Report)<<"}\n";
}

template<class Verify> unsigned timed(Room& r,const std::array<Claim,8>& mix,
                                     int round,const char* name,Verify verify) {
    unsigned checksum=0;
    auto begin=std::chrono::steady_clock::now();
    for (unsigned i=0;i<8192;++i) {
        const auto& q=mix[i%mix.size()];
        auto x=verify(q,detail::observe(r.store,r.dir,r.reader,q,2));
        checksum+=1+unsigned(x.decision)*81+unsigned(x.pre)*27+unsigned(x.post)*9+
                  unsigned(x.identity)*3+unsigned(x.eligibility)+unsigned(x.observed)*324;
    }
    auto elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now()-begin).count();
    std::cout<<"{\"round\":"<<round<<",\"mode\":\""<<name
             <<"\",\"calls\":8192,\"ns\":"<<elapsed<<",\"checksum\":"<<checksum<<"}\n";
    return checksum;
}

// Lower-work control only. Consume live facts without checking the claim.
// It must never supply a use decision.
unsigned observation(Room& r,const std::array<Claim,8>& mix,int round) {
    unsigned sum=0;
    auto begin=std::chrono::steady_clock::now();
    for (unsigned i=0;i<8192;++i) {
        const auto& q=mix[i%mix.size()];
        const auto o=detail::observe(r.store,r.dir,r.reader,q,2);
        sum+=unsigned(o.status)+unsigned(o.eligible.value_or(false))+
             unsigned(o.witness ? o.witness->mean_mc : 0);
    }
    auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now()-begin).count();
    CHECK(sum==8192u*21500u+5u*1024u);
    std::cout<<"{\"round\":"<<round<<",\"mode\":\"observe-only\",\"calls\":8192,\"ns\":"
             <<ns<<",\"checksum\":"<<sum<<"}\n";
    return sum;
}
void cost() {
    Room room;
    std::array<Claim,8> mix;
    mix.fill(room.original);
    mix[1].request.budget.kib=63;
    ++mix[2].candidate->mean_mc;
    mix[3].candidate.reset();
    mix[4].binding.reset();
    mix[5].use=Use::history;
    ++mix[6].candidate->producer.serial;
    for (int round=0;round<6;++round) {
        auto plain=[&]{ return timed(room,mix,round,"explicit",ordinary); };
        auto layer=[&]{ return timed(room,mix,round,"contract",detail::evaluate); };
        if (round%3==0) observation(room,mix,round);
        unsigned first=round%2 ? plain():layer();
        if (round%3==1) observation(room,mix,round);
        unsigned second=round%2 ? layer():plain();
        if (round%3==2) observation(room,mix,round);
        CHECK(first==second);
    }
    CHECK(room.store.metrics().calculations==1);
}
} // namespace
int main() {
    cases();
    finite();
    cost();
}
