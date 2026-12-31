// SPDX-License-Identifier: MIT
// Reuse the same storage with a new identity. Never examine uninitialized bytes.
#include <rove/derived_result.hpp>
#include <iostream>
#include <new>
#include <type_traits>

namespace {
using namespace rove::derived::v1;
static_assert(std::is_trivially_default_constructible_v<Record>);
static_assert(std::is_trivially_copyable_v<Record>);
static_assert(!std::is_copy_constructible_v<Store>);
constexpr Tick ms=1000000;
void need(bool ok) { if (!ok) throw std::logic_error("slot boundary failure"); }

void verify(const Record& r,Tick sid,Tick serial,Tick attempt) {
    const auto t=(serial-1)*10*ms;
    const auto& api=r.api;
    const auto& a=r.dependencies[0];
    const auto& b=r.dependencies[1];
    const int left=21000+int(sid);
    need(r.id.session==sid && r.id.serial==serial && r.producer.session==sid &&
         r.producer.serial==attempt && r.produced==t+ms && r.until==t+6*ms &&
         r.mean_mc==(left+22000)/2);
    need(api.function==cap::Function::mean && api.major==1 && api.minor==sid%2 &&
         api.adapter==1 && api.input.shape==cap::Shape::series && api.input.schema==1 &&
         api.output.shape==cap::Shape::scalar && api.output.schema==1 &&
         api.input.unit==cap::Unit::milli_c && api.output.unit==cap::Unit::milli_c);
    need(a.sample.sequence==1 && a.sample.stamp_ns==0 && a.sample.value==left &&
         a.until==50*ms && b.sample.sequence==serial && b.sample.stamp_ns==t &&
         b.sample.value==22000 && b.until==t+6*ms);
}

unsigned unreadable(Store& s,Permit p) {
    unsigned n=0;
    for (Tick serial=s.retained()+1;serial<=5;++serial) {
        const Version v{p.session,serial};
        auto r=s.read(p,v);
        need(r.status==Status::unknown && !r.current && !r.attempt && !s.history(p,v));
        ++n;
    }
    return n;
}
}

int main() {
    alignas(Store) unsigned char place[sizeof(Store)];
    std::fill_n(place,sizeof(place),0xa5);
    unsigned blocked=0;
    Permit previous{};
    for (Tick sid=1;sid<=64;++sid) {
        auto& s=*::new(static_cast<void*>(place)) Store(sid);
        Policy access{mean(unsigned(sid%2)),50*ms,true};
        auto p=s.configure(1,access).value();
        need(!s.retained() && s.request(p).status==Status::unknown);
        blocked+=unreadable(s,p);
        if (sid>1) {
            need(s.read(previous,{sid-1,1}).status==Status::denied);
            need(s.read(p,{sid-1,1}).status==Status::unknown && !s.history(p,{sid-1,1}));
        }
        need(s.ingest(1,{{1,0,21000+int(sid)},50*ms}));
        for (Tick i=1;i<=4;++i) {
            const Tick t=(i-1)*10*ms;
            need(s.advance(t) && s.ingest(2,{{i,t,22000},t+6*ms}) && s.advance(t+ms));
            const auto abandoned=s.request(p).attempt.value();
            need(s.abandon(abandoned) && s.finish(abandoned).status==Status::unknown);
            const auto revoked=s.request(p).attempt.value();
            p=s.configure(1,access).value();
            need(s.finish(revoked).status==Status::denied && s.retained()==i-1);
            const auto attempt=s.request(p).attempt.value();
            need(attempt.serial==3*i);
            blocked+=unreadable(s,p);
            auto accepted=s.finish(attempt);
            need(accepted.status==Status::valid && s.retained()==i);
            verify(accepted.current.value(),sid,i,3*i);
            need(s.finish(attempt).status==Status::unknown);
            verify(s.request(p).current.value(),sid,i,3*i);
            blocked+=unreadable(s,p);
            need(s.advance(t+6*ms));
            for (Tick j=1;j<=i;++j) {
                const Version v{sid,j};
                auto read=s.read(p,v);
                auto h=s.history(p,v).value();
                need(!read.current && read.status==(i==j ? Status::expired : Status::superseded)
                     && read.status==h.validity);
                verify(h.record,sid,j,3*j);
            }
        }
        need(s.ingest(2,{{5,36*ms,22000},46*ms}) && s.request(p).status==Status::full);
        need(!s.read(p,{sid,0}).current && !s.history(p,{sid,0}));
        previous=p;
        s.~Store();
    }
    std::cout<<"{\"sessions\":64,\"checked_commits\":256,\"forbidden_reads\":"<<blocked
             <<",\"input_bytes\":"<<sizeof(Input)<<",\"record_bytes\":"<<sizeof(Record)
             <<",\"store_bytes\":"<<sizeof(Store)<<"}\n";
}
