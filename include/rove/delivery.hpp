// SPDX-License-Identifier: MIT
#pragma once
#include "runtime.hpp"

namespace rove::delivery::v1 {
using Time = std::uint64_t;
struct Grant {
    unsigned version = 1;
    Time max_age_ns = 0, lease_until = 0;
    bool history = false, hints = false;
};
enum class Code { empty, live, stale, history, evicted, denied, clock, missing, limited };
template<class T> struct Receipt {
    Code code;
    std::optional<T> value{};
    Time sequence{}, skipped{};
};
enum class Phase { none, pending, corrected, invalidated, denied, clock };
// A scalar forecast of the channel's documented primary quantity, never a T.
struct Estimate {
    Time source, issue, target, expiry, model;
    double center, half_width;
};
struct Notice {
    Phase phase;
    std::optional<Estimate> estimate{};
    Time source{}, correction{};
};

// One serialized owner, no user callbacks. Tickets expire with their channel.
template<class T, std::size_t Readers, std::size_t Depth, class Traits = MessageTraits<T>>
class Channel final {
    static_assert(Readers && Depth && std::is_trivially_copyable_v<T>);
public:
    class Ticket {
        friend class Channel;
        const Channel* owner{};
        std::size_t index{};
        Time generation{};
    public:
        explicit operator bool() const noexcept { return owner != nullptr; }
    };
private:
    struct Slot {
        Grant grant{};
        Time generation{}, floor{}, cursor{};
        Notice notice{Phase::none};
    };
    std::array<Slot, Readers> slots{};
    std::array<std::optional<T>, Depth> ring{};
    Time now{}, count{}, serial{};
    const T& latest() const { return *ring[(count-1)%Depth]; }
    bool advance(Time at) {
        if (at < now || at > max_time) return false;
        now = at;
        return true;
    }
    Slot* find(Ticket t) {
        if (t.owner != this) return nullptr;
        auto& s = slots[t.index];
        return s.generation == t.generation && now < s.grant.lease_until ? &s : nullptr;
    }
    void expire(Slot& s) {
        auto& n = s.notice;
        if (n.estimate && (now >= n.estimate->expiry ||
            now - Traits::stamp_ns(latest()) > s.grant.max_age_ns))
            n = {Phase::invalidated, {}, n.source};
    }
public:
    Channel() = default;
    Channel(const Channel&) = delete;
    Channel& operator=(const Channel&) = delete;

    Ticket subscribe(Grant g, Time at) {
        if (!advance(at) || g.version != 1 || !g.max_age_ns || g.max_age_ns > max_time ||
            g.lease_until <= now || g.lease_until > max_time || serial == max_sequence) return {};
        for (std::size_t i=0; i<Readers; ++i) {
            auto& s = slots[i];
            if (now < s.grant.lease_until) continue;
            s = {g, ++serial, count ? Traits::sequence(latest()) : 0, count};
            Ticket t;
            t.owner=this;
            t.index=i;
            t.generation=serial;
            return t;
        }
        return {};
    }
    bool cancel(Ticket t) {
        auto* s=find(t);
        if (!s) return false;
        *s = {};
        return true;
    }
    bool publish(const T& v, Time at) {
        if (!advance(at) || !Traits::valid(v)) return false;
        const auto seq=Traits::sequence(v), stamp=Traits::stamp_ns(v);
        if (!seq || seq > max_sequence || stamp > now ||
            (count && (seq <= Traits::sequence(latest()) || stamp < Traits::stamp_ns(latest()))))
            return false;
        for (auto& s:slots) {
            auto& n=s.notice;
            if (!n.estimate) continue;
            expire(s);
            if (!n.estimate) continue;
            const auto target=n.estimate->target;
            // This profile only supports a single step. Any other next stamp invalidates.
            n = stamp == target ? Notice{Phase::corrected, {}, n.source, seq}
                                    : Notice{Phase::invalidated, {}, n.source};
        }
        ring[count%Depth]=v;
        ++count;
        return true;
    }
    // A read consumes the latest unread snapshot. Recheck fresh() before painting.
    Receipt<T> read(Ticket t, Time at) {
        if (!advance(at)) return {Code::clock};
        auto* s=find(t);
        if (!s) return {Code::denied};
        if (s->cursor == count) return {Code::empty};
        const auto skipped=count-s->cursor-1;
        s->cursor=count;
        const auto seq=Traits::sequence(latest());
        if (now - Traits::stamp_ns(latest()) > s->grant.max_age_ns)
            return {Code::stale, {}, seq, skipped};
        return {Code::live, latest(), seq, skipped};
    }
    bool fresh(Ticket t, Time sequence, Time at) {
        if (!advance(at)) return false;
        auto* s=find(t);
        return s && count && sequence > s->floor && sequence == Traits::sequence(latest()) &&
               now - Traits::stamp_ns(latest()) <= s->grant.max_age_ns;
    }
    Receipt<T> recover(Ticket t, Time seq, Time at) {
        if (!advance(at)) return {Code::clock};
        auto* s=find(t);
        if (!s || !s->grant.history || seq <= s->floor) return {Code::denied};
        if (!count || seq > Traits::sequence(latest())) return {Code::missing};
        for (const auto& v:ring)
            if (v && Traits::sequence(*v)==seq) return {Code::history, v, seq};
        return {count > Depth && seq < Traits::sequence(*ring[count%Depth])
                ? Code::evicted : Code::missing};
    }
    bool suggest(Ticket t, Estimate e, Time at) {
        if (!advance(at)) return false;
        auto* s=find(t);
        if (!s || !s->grant.hints || s->notice.phase!=Phase::none || !e.model ||
            !fresh(t,e.source,at) || e.issue!=now || e.target<=now ||
            e.target>=e.expiry || e.expiry>s->grant.lease_until ||
            !std::isfinite(e.center) || !std::isfinite(e.half_width) || e.half_width<0) return false;
        s->notice={Phase::pending,e,e.source};
        return true;
    }
    Notice notice(Ticket t, Time at) {
        if (!advance(at)) return {Phase::clock};
        auto* s=find(t);
        if (!s || !s->grant.hints) return {Phase::denied};
        expire(*s);
        auto n=s->notice;
        if (!n.estimate) s->notice={Phase::none};
        return n;
    }
};
} // namespace rove::delivery::v1
