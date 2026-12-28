// SPDX-License-Identifier: MIT
#pragma once
#include <rove/runtime.hpp>
#include <atomic>

namespace rove::display {
// One single-threaded owner, one fixed-cadence scalar stream per field.
// Only the owner advances time and admits observations or model output.
using Tick = std::uint64_t;
struct Demand {
    Id field;
    Tick freshness;
    bool hints = false;
    double tolerance = 0;
};
struct Grant {
    Id field;
    Tick until;
    Tick max_age;
    bool hints = false;
    double max_width = 0;
};
struct Observation {
    Id field;
    Tick sequence, capture, received, visible;
    double value;
};
struct Hint {
    Id field;
    Tick source, issue, target, expiry;
    double estimate, width;
    unsigned revision;
};
struct View {
    Observation measured;
    std::optional<Hint> speculative;
    std::optional<Tick> hint_visible;
};

template<Id Fields, Id Readers>
class Panel final {
    static_assert(Fields && Readers);
public:
    class Ticket {
        friend class Panel;
        Tick owner_, serial_;
        Id index_;
        Ticket(Tick owner, Tick serial, Id index) noexcept
            : owner_(owner), serial_(serial), index_(index) {}
    };
private:
    struct Slot {
        Tick serial{};
        Demand demand{};
        Tick until{}, previous{}, delivered{};
        std::optional<Observation> last;
        std::optional<Hint> hint;
        bool offered{};
    };
    struct Mark { Tick sequence{}, capture{}; bool continuous{}; };
    std::array<Slot, Readers> slots_{};
    std::array<Mark, Fields> marks_{};
    inline static std::atomic<Tick> next_{0};
    static Tick identity() {
        Tick n = next_.load();
        for (;;) {
            if (n >= max_sequence) throw std::overflow_error("display identity");
            if (next_.compare_exchange_weak(n,n+1)) return n+1;
        }
    }
    const Tick step_, owner_;
    Tick clock_{}, serial_{};
    bool stopped_{};
    bool valid(Ticket t) const noexcept {
        return !stopped_ && t.owner_==owner_ && t.index_<Readers &&
               slots_[t.index_].serial==t.serial_ && t.serial_;
    }
public:
    explicit Panel(Tick step) : step_(step), owner_(identity()) {
        if (!step || step>max_time) throw std::invalid_argument("display cadence");
    }
    Panel(const Panel&) = delete;
    Panel& operator=(const Panel&) = delete;

    bool advance(Tick now) noexcept {
        if (stopped_ || now<clock_ || now>max_time) {
            stopped_=true;
            for (auto& slot:slots_) slot={};
            return false;
        }
        clock_=now;
        for (auto& s:slots_) {
            if (!s.serial) continue;
            if (now>=s.until) s={};
            else if (s.last && now-s.last->capture>s.demand.freshness) {
                s.last.reset();
                s.hint.reset();
            } else if (s.hint && now>=s.hint->expiry) s.hint.reset();
        }
        return true;
    }

    std::optional<Ticket> subscribe(Demand d, Grant g) noexcept {
        if (stopped_ || serial_>=max_sequence || d.field>=Fields || g.field!=d.field ||
            !d.freshness || d.freshness>g.max_age || g.max_age>max_time ||
            g.until<=clock_ || g.until>max_time ||
            (d.hints && (!g.hints || !std::isfinite(g.max_width) ||
             !std::isfinite(d.tolerance) || d.tolerance<=0 || d.tolerance>g.max_width)))
            return {};
        for (Id i=0;i<Readers;++i) if (!slots_[i].serial) {
            Slot& s=slots_[i];
            s.serial=++serial_;
            s.demand=d;
            s.until=g.until;
            return Ticket(owner_,serial_,i);
        }
        return {};
    }

    bool revoke(Ticket t) noexcept {
        if (!valid(t)) return false;
        slots_[t.index_]={};
        return true;
    }

    bool gap(Id field) noexcept {
        if (stopped_ || field>=Fields) return false;
        marks_[field].continuous=false;
        for (auto& s:slots_) if (s.serial && s.demand.field==field) s.hint.reset();
        return true;
    }

    bool observe(Observation x) noexcept {
        if (stopped_ || x.field>=Fields) return false;
        auto& m=marks_[x.field];
        if (x.sequence<=m.sequence || x.sequence>max_sequence ||
            (m.sequence && x.capture<=m.capture) || x.capture>x.received ||
            x.received>x.visible || x.visible!=clock_ || !std::isfinite(x.value)) {
            gap(x.field);
            return false;
        }
        const bool adjacent=m.continuous && m.sequence && x.sequence==m.sequence+1 && x.capture-m.capture==step_;
        m={x.sequence,x.capture,true};
        for (auto& s:slots_) if (s.serial && s.demand.field==x.field) {
            s.hint.reset();
            s.offered=!adjacent || s.previous+1!=x.sequence || !s.previous;
            s.previous=x.sequence;
            if (clock_-x.capture<=s.demand.freshness) s.last=x;
            else s.last.reset();
        }
        return true;
    }

    bool offer(Ticket t, Hint h) noexcept {
        if (!valid(t)) return false;
        auto& s=slots_[t.index_];
        if (!s.demand.hints || !s.last || s.offered || h.field!=s.demand.field ||
            h.source!=s.last->sequence || !marks_[h.field].continuous) return false;
        s.offered=true; // one attempt per source, including model rejection
        if (h.revision!=1 || h.issue<s.last->visible || h.issue>clock_ ||
            clock_>=h.target || h.target-s.last->capture!=step_ ||
            h.expiry<=h.target || h.expiry>max_time || h.expiry-h.target>step_ ||
            h.target>=s.until || step_>s.demand.freshness ||
            !std::isfinite(h.estimate) || !std::isfinite(h.width) ||
            h.width<0 || h.width>s.demand.tolerance) return false;
        s.delivered=clock_;
        s.hint=h;
        return true;
    }

    std::optional<View> read(Ticket t) const noexcept {
        if (!valid(t)) return {};
        const auto& s=slots_[t.index_];
        if (!s.last) return {};
        View out{*s.last,{},{}};
        if (s.hint && clock_>=s.hint->target) {
            out.speculative=s.hint;
            out.hint_visible=s.delivered;
        }
        return out;
    }
};
} // namespace rove::display
