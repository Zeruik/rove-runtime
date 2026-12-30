// SPDX-License-Identifier: MIT
#pragma once
#include <rove/runtime.hpp>
#include <array>
#include <optional>
#include <tuple>

// Trusted synthetic room declarations. No callbacks, reservation or transport.
namespace rove::capability::v1 {
using Tick = std::uint64_t;
using Key = std::uint32_t;
enum Domain : unsigned { environment = 1, teaching = 2, statistics = 4 };
enum Trait : unsigned { portable = 1, low_power = 2, offline = 4 };
enum class Platform { any, windows, linux };
enum class Function { read, mean };
enum class Unit { milli_c, celsius, milli_percent_rh, fraction_rh };
enum class Shape { scalar, series };
struct Port {
    Shape shape;
    Unit unit;
    unsigned schema;
};
struct Contract {
    Function function;
    unsigned major, minor, adapter;
    Port input, output;
};
struct Resources {
    unsigned slots, kib;
};
struct Capability {
    Key id;
    Contract api;
    Resources need;
    Tick duration_ns;
    bool permitted = false;
};
struct Node {
    Key id;
    unsigned domains, traits;
    Platform platform;
    State state;
    Tick until_ns;
    Resources available, reserve;
    std::array<std::optional<Capability>, 3> offers{};
};
struct Request {
    Contract api;
    unsigned domains, traits;
    Platform platform;
    Resources budget;
    Tick deadline_ns;
};
struct Binding {
    Tick session, revision;
    Key node, capability;
};
enum class Change { ok, invalid, stale, exhausted };
// In progression order. Report the deepest stage reached by any one offer.
enum class Reason { invalid, absent, labels, version, ports, denied, inactive,
                    expired, deadline, resources, matched };
struct Match {
    Reason reason;
    std::optional<Binding> binding;
};

class Directory {
    struct Row {
        Tick revision = 0;
        std::optional<Node> node;
    };
    std::array<Row, 8> rows{};
    Tick session, now = 0;

    static bool tags(unsigned d, unsigned t, Platform p) {
        return !(d & ~(environment | teaching | statistics)) &&
               !(t & ~(portable | low_power | offline)) &&
               (p == Platform::any || p == Platform::windows || p == Platform::linux);
    }
    static bool valid(const Contract& c) {
        return c.major && c.adapter && c.input.schema && c.output.schema &&
               c.input.unit >= Unit::milli_c && c.input.unit <= Unit::fraction_rh &&
               c.output.unit == c.input.unit && c.output.shape == Shape::scalar &&
               ((c.function == Function::read && c.input.shape == Shape::scalar) ||
                (c.function == Function::mean && c.input.shape == Shape::series));
    }
    static bool fits(Resources need, Resources limit) {
        return need.slots <= limit.slots && need.kib <= limit.kib;
    }
    static bool equal(Port a, Port b) {
        return a.shape == b.shape && a.unit == b.unit && a.schema == b.schema;
    }
    bool valid(const Node& n) const {
        if (!n.domains || !tags(n.domains,n.traits,n.platform) || n.platform == Platform::any ||
            (n.state != State::configured && n.state != State::active && n.state != State::paused) ||
            n.until_ns <= now || n.until_ns > max_time || !fits(n.reserve,n.available)) return false;
        for (unsigned i = 0; i < n.offers.size(); ++i) {
            if (!n.offers[i]) continue;
            const auto& c = *n.offers[i];
            if (!c.id || !valid(c.api) || !c.need.slots || !c.need.kib ||
                !c.duration_ns || c.duration_ns > max_time) return false;
            for (unsigned j = 0; j < i; ++j)
                if (n.offers[j] && n.offers[j]->id == c.id) return false;
        }
        return true;
    }
    Reason evaluate(const Node& n, const Capability& c, const Request& r) const {
        const auto& a = c.api;
        if (a.function != r.api.function) return Reason::absent;
        if ((n.domains & r.domains) != r.domains || (n.traits & r.traits) != r.traits ||
            (r.platform != Platform::any && n.platform != r.platform)) return Reason::labels;
        if (a.major != r.api.major || a.minor < r.api.minor || a.adapter != r.api.adapter)
            return Reason::version;
        if (!equal(a.input,r.api.input) || !equal(a.output,r.api.output)) return Reason::ports;
        if (!c.permitted) return Reason::denied;
        if (n.state != State::active) return Reason::inactive;
        if (now >= n.until_ns) return Reason::expired;
        if (c.duration_ns >= std::min(n.until_ns,r.deadline_ns) - now) return Reason::deadline;
        Resources spare{n.available.slots-n.reserve.slots,n.available.kib-n.reserve.kib};
        if (!fits(c.need,spare) || !fits(c.need,r.budget)) return Reason::resources;
        return Reason::matched;
    }
    static bool valid(const Request& r) {
        return valid(r.api) && tags(r.domains,r.traits,r.platform) &&
               r.deadline_ns && r.deadline_ns <= max_time;
    }
public:
    explicit Directory(Tick unique_session) : session(unique_session) {
        if (!session) throw std::invalid_argument("zero capability session");
    }
    Directory(const Directory&) = delete;
    Directory& operator=(const Directory&) = delete;
    bool advance(Tick tick) {
        if (tick < now || tick > max_time) return false;
        now = tick;
        return true;
    }
    Tick revision(Key id) const {
        return id && id <= rows.size() ? rows[id-1].revision : 0;
    }
    const Node* describe(Key id) const {
        return id && id <= rows.size() && rows[id-1].node ? &*rows[id-1].node : nullptr;
    }
    // A replacement updates all offers together. Retain the revision after removal.
    Change replace(Key id, Tick expected, const std::optional<Node>& next) {
        if (!id || id > rows.size()) return Change::invalid;
        auto& row = rows[id-1];
        if (expected != row.revision) return Change::stale;
        if (expected == max_time) return Change::exhausted;
        if (next ? next->id != id || !valid(*next) : !row.node) return Change::invalid;
        row.node = next;
        ++row.revision;
        return Change::ok;
    }
    Match select(const Request& r) const {
        if (!valid(r)) return {Reason::invalid,{}};
        if (now >= r.deadline_ns) return {Reason::deadline,{}};
        Match m{Reason::absent,{}};
        std::tuple<Tick,Key,Key> best{};
        for (const auto& row : rows) if (row.node) {
            const auto& n = *row.node;
            for (const auto& c : n.offers) if (c) {
                const auto reason = evaluate(n,*c,r);
                m.reason = std::max(m.reason,reason);
                if (reason != Reason::matched) continue;
                const auto rank = std::make_tuple(c->duration_ns,n.id,c->id);
                if (!m.binding || rank < best) {
                    best = rank;
                    m.binding = Binding{session,row.revision,n.id,c->id};
                }
            }
        }
        return m;
    }
    // Recheck one selected offer. This does not attest to delivery or reserve it.
    bool eligible(Binding b, const Request& r) const {
        auto n = describe(b.node);
        if (!n || b.session != session || b.revision != revision(b.node) ||
            !valid(r) || now >= r.deadline_ns) return false;
        for (const auto& c : n->offers)
            if (c && c->id == b.capability) return evaluate(*n,*c,r) == Reason::matched;
        return false;
    }
};
} // namespace rove::capability::v1
