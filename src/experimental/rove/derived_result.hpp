// SPDX-License-Identifier: MIT
#pragma once
#include <rove/capability.hpp>
#include <rove/local_graph.hpp>

// Local, serialized, synthetic room only. No executor, receipt or observation publication.
namespace rove::derived::v1 {
namespace cap = rove::capability::v1;
using Tick = std::uint64_t;
using Sample = graph::v1::Scalar<1>;
struct Input {
    Sample sample;
    Tick until;
};
using Sources = std::array<Input,2>; // stable room sensor slots 1, 2 in one session
struct Version { Tick session, serial; };
struct Attempt { Tick session, serial; };
struct Permit { Tick session, revision; unsigned reader; };
struct Policy {
    cap::Contract api;
    Tick until;
    bool history;
};
struct Record {
    Version id;
    Attempt producer;
    cap::Contract api;
    Sources dependencies;
    Tick produced, until;
    int mean_mc;
};
enum class Status { valid, expired, superseded, unknown, denied, incompatible,
                    pending, busy, full };
struct Reply {
    Status status;
    std::optional<Record> current{};
    std::optional<Attempt> attempt{};
};
struct History {
    Status validity;
    Record record;
};

inline cap::Contract mean(unsigned minor = 0) {
    return {cap::Function::mean,1,minor,1,{cap::Shape::series,cap::Unit::milli_c,1},
            {cap::Shape::scalar,cap::Unit::milli_c,1}};
}

namespace detail {
// Only two exact contracts. All other fields are fixed, never silently normalized.
inline bool supported(const cap::Contract& c) {
    const auto a = mean();
    return c.function==a.function && c.major==a.major && c.minor<=1 &&
           c.adapter==a.adapter && c.input.unit==a.input.unit && c.output.unit==a.output.unit &&
           c.input.shape==a.input.shape && c.output.shape==a.output.shape &&
           c.input.schema==a.input.schema && c.output.schema==a.output.schema;
}
struct Counts {
    unsigned changes=0, checks=0, hits=0, calculations=0;
};
// Both operands are required by every record. Each accepted source change
// supersedes the entire retained prefix, even when the numeric value repeats.
struct Prefix {
    Tick through = 0;
    void changed(Tick size) { through=size; }
    bool superseded(const Record& r, const Sources&, Counts& counts) const {
        ++counts.checks;
        return r.id.serial<=through;
    }
};

template<class Dependencies>
class Bank {
    struct Access {
        Tick revision = 0;
        std::optional<Policy> policy;
    };
    struct Pending {
        Attempt attempt;
        Permit owner;
        Sources captured;
    };
    const Tick session;
    Tick now=0, attempts=0, size=0;
    Sources sources{};
    std::array<Access,2> readers{};
    std::array<Record,4> archive{};
    std::array<Tick,2> latest{}; // result serial per exact contract
    std::optional<Pending> running;
    Dependencies dependencies;
    Counts counts;

    const Policy* policy(Permit p) const {
        if (p.session!=session || !p.reader || p.reader>readers.size()) return nullptr;
        const auto& access=readers[p.reader-1];
        if (!access.policy || p.revision!=access.revision) return nullptr;
        return &*access.policy;
    }
    Status validity(const Record& r) {
        if (dependencies.superseded(r,sources,counts)) return Status::superseded;
        return now>=r.until ? Status::expired : Status::valid;
    }
    bool owns(Attempt a) const {
        return running && a.session==session && a.serial==running->attempt.serial;
    }
public:
    explicit Bank(Tick unique_session):session(unique_session) {
        if (!session) throw std::invalid_argument("zero result session");
    }
    Bank(const Bank&)=delete;
    Bank& operator=(const Bank&)=delete;
    Counts metrics() const { return counts; }
    Tick retained() const { return size; }
    bool advance(Tick t) {
        if (t<now || t>max_time) return false;
        now=t;
        return true;
    }
    bool ingest(unsigned slot, Input input) {
        if (!slot || slot>sources.size() || !input.sample.valid() ||
            input.sample.stamp_ns>now || input.until<=now || input.until>max_time ||
            input.sample.sequence<=sources[slot-1].sample.sequence) return false;
        sources[slot-1]=input;
        dependencies.changed(size);
        ++counts.changes;
        return true;
    }
    // Caller is the sole trusted policy writer. An empty policy revokes access.
    std::optional<Permit> configure(unsigned reader, std::optional<Policy> next) {
        if (!reader || reader>readers.size() ||
            (next && (!supported(next->api) || next->until<=now || next->until>max_time)))
            return {};
        auto& a=readers[reader-1];
        if (a.revision==max_sequence) return {};
        a.policy=next;
        return Permit{session,++a.revision,reader};
    }
    Reply read(Permit reader, Version id) {
        const auto* p=policy(reader);
        if (!p) return {Status::denied};
        if (now>=p->until) return {Status::expired};
        if (id.session!=session || !id.serial || id.serial>size) return {Status::unknown};
        const auto& r=archive[id.serial-1];
        if (p->api.minor!=r.api.minor) return {Status::incompatible};
        auto state=validity(r);
        if (state!=Status::valid) return {state};
        return {state,r};
    }
    std::optional<History> history(Permit reader, Version id) {
        const auto* p=policy(reader);
        if (!p || now>=p->until || !p->history || id.session!=session ||
            !id.serial || id.serial>size) return {};
        const auto& r=archive[id.serial-1];
        if (p->api.minor!=r.api.minor) return {};
        return History{validity(r),r};
    }
    // Only an explicit request may open a new attempt. No implicit retry on read.
    Reply request(Permit reader) {
        const auto* p=policy(reader);
        if (!p) return {Status::denied};
        if (now>=p->until) return {Status::expired};
        for (const auto& s:sources) if (!s.sample.sequence) return {Status::unknown};
        for (const auto& s:sources) if (now>=s.until) return {Status::expired};
        auto serial=latest[p->api.minor];
        if (serial) {
            auto cached=read(reader,{session,serial});
            if (cached.current) {
                ++counts.hits;
                return cached;
            }
        }
        if (running) return {Status::busy};
        if (size==archive.size() || attempts==max_sequence) return {Status::full};
        running=Pending{{session,++attempts},reader,sources};
        return {Status::pending,{},running->attempt};
    }
    // Release an unresolved local attempt without inferring that it succeeded.
    bool abandon(Attempt a) {
        if (!owns(a)) return false;
        running.reset();
        return true;
    }
    Reply finish(Attempt a) {
        if (!owns(a)) return {Status::unknown};
        auto job=*running;
        running.reset();
        auto p=policy(job.owner);
        if (!p) return {Status::denied};
        if (now>=p->until) return {Status::expired};
        for (unsigned i=0;i<sources.size();++i) {
            ++counts.checks;
            if (job.captured[i].sample.sequence!=sources[i].sample.sequence)
                return {Status::superseded};
        }
        const auto until=std::min(sources[0].until,sources[1].until);
        if (now>=until) return {Status::expired};
        // Scalar<1> bounds make the sum safe. Division truncates toward zero.
        int mc=(sources[0].sample.value+sources[1].sample.value)/2;
        auto& r=archive[size];
        r={{session,size+1},a,p->api,job.captured,now,until,mc};
        latest[p->api.minor]=++size;
        ++counts.calculations;
        return {Status::valid,r};
    }
};
} // namespace detail
using Store = detail::Bank<detail::Prefix>;
} // namespace rove::derived::v1
