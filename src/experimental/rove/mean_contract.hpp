// SPDX-License-Identifier: MIT
#pragma once
#include <rove/derived_result.hpp>

// Runtime checks for the two-input synthetic room mean. No proof or dispatch.
namespace rove::contract::v1 {
namespace d = rove::derived::v1;
namespace c = rove::capability::v1;
enum class Use { current, history };
enum class Check { unknown, pass, fail };
enum class Decision { unknown, reject, current, historical };
struct Claim {
    Use use;
    d::Version expected;
    c::Request request;
    std::optional<c::Binding> binding;
    std::optional<d::Record> candidate;
};
struct Report {
    Check pre, post, identity, eligibility;
    d::Status observed;
    Decision decision;
};

namespace detail {
struct Observation {
    std::optional<d::Tick> tick;
    std::optional<bool> eligible;
    d::Status status = d::Status::unknown;
    std::optional<d::Record> witness;
};
// Serialized tick supplied by the caller. A missing or regressing clock cannot
// produce a current verdict. Neither read path initiates a new computation.
inline Observation observe(d::Store& bank, c::Directory& directory, d::Permit reader,
                           const Claim& claim, std::optional<d::Tick> tick) {
    if (!tick || !bank.advance(*tick) || !directory.advance(*tick)) return {};
    if (claim.use==Use::history) {
        auto h=bank.history(reader,claim.expected);
        if (!h) return {tick,{},d::Status::unknown,{}};
        return {tick,{},h->validity,h->record};
    }
    if (claim.use!=Use::current) return {};
    auto observed=bank.read(reader,claim.expected);
    Observation o{tick,{},observed.status,observed.current};
    if (claim.binding) o.eligible=directory.eligible(*claim.binding,claim.request);
    return o;
}
inline bool same(c::Port a,c::Port b) {
    return a.shape==b.shape && a.unit==b.unit && a.schema==b.schema;
}
inline bool same(c::Contract a,c::Contract b) {
    return a.function==b.function && a.major==b.major && a.minor==b.minor &&
           a.adapter==b.adapter && same(a.input,b.input) && same(a.output,b.output);
}
inline bool precondition(const d::Record& r,const c::Contract& requested) {
    if (!same(r.api,requested) || requested.minor>1 || !same(requested,d::mean(requested.minor)))
        return false;
    for (const auto& input:r.dependencies)
        if (!input.sample.valid() || input.sample.stamp_ns>r.produced ||
            r.produced>=input.until || input.until>max_time) return false;
    return true;
}
inline bool postcondition(const d::Record& r) {
    const auto& x=r.dependencies[0];
    const auto& y=r.dependencies[1];
    const auto sum=std::int64_t{x.sample.value}+y.sample.value;
    const auto residual=sum-std::int64_t{2}*r.mean_mc;
    // Truncation toward zero leaves a remainder of zero or one with the sum's sign.
    return (residual==0 || (sum>0 && residual==1) || (sum<0 && residual==-1)) &&
           r.until==std::min(x.until,y.until);
}
inline bool identical(const d::Record& a,const d::Record& b,d::Version expected) {
    if (!expected.session || !expected.serial || a.id.session!=expected.session ||
        a.id.serial!=expected.serial || b.id.session!=expected.session ||
        b.id.serial!=expected.serial || a.producer.session!=expected.session ||
        !a.producer.serial || a.producer.session!=b.producer.session ||
        a.producer.serial!=b.producer.serial || !same(a.api,b.api) || a.produced!=b.produced ||
        a.until!=b.until || a.mean_mc!=b.mean_mc) return false;
    for (unsigned i=0;i<a.dependencies.size();++i) {
        const auto& x=a.dependencies[i];
        const auto& y=b.dependencies[i];
        if (x.sample.sequence!=y.sample.sequence || x.sample.stamp_ns!=y.sample.stamp_ns ||
            x.sample.value!=y.sample.value || x.until!=y.until) return false;
    }
    return true;
}
inline Check check(bool value) { return value ? Check::pass : Check::fail; }
inline Report evaluate(const Claim& q,const Observation& o) {
    Report r{Check::unknown,Check::unknown,Check::unknown,Check::unknown,o.status,Decision::unknown};
    if (q.candidate) {
        const auto& v=*q.candidate;
        r.pre=check(precondition(v,q.request.api));
        if (r.pre==Check::pass) r.post=check(postcondition(v));
        // A contradiction is known even if no corroborating record is available.
        if (!v.id.session || !v.id.serial || !v.producer.serial ||
            v.producer.session!=v.id.session || v.id.session!=q.expected.session ||
            v.id.serial!=q.expected.serial) r.identity=Check::fail;
        else if (o.witness) r.identity=check(identical(v,*o.witness,q.expected));
    }
    if (q.use==Use::history) {
        if (o.witness && o.tick) r.eligibility=check(o.witness->produced<=*o.tick);
    } else if (q.use==Use::current) {
        if (o.status!=d::Status::unknown && o.status!=d::Status::valid)
            r.eligibility=Check::fail;
        else if (o.eligible && !*o.eligible) r.eligibility=Check::fail;
        else if (o.tick && o.eligible && o.status==d::Status::valid && o.witness)
            r.eligibility=check(o.witness->produced<=*o.tick && *o.tick<o.witness->until);
    } else r.eligibility=Check::fail;
    if (r.pre==Check::fail || r.post==Check::fail || r.identity==Check::fail ||
        r.eligibility==Check::fail) r.decision=Decision::reject;
    else if (r.pre==Check::pass && r.post==Check::pass && r.identity==Check::pass &&
             r.eligibility==Check::pass)
        r.decision=q.use==Use::current ? Decision::current : Decision::historical;
    return r;
}
} // namespace detail

inline Report inspect(d::Store& bank,c::Directory& directory,d::Permit reader,
                      const Claim& q,std::optional<d::Tick> tick) {
    return detail::evaluate(q,detail::observe(bank,directory,reader,q,tick));
}
} // namespace rove::contract::v1
