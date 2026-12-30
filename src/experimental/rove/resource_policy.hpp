// SPDX-License-Identifier: MIT
#pragma once
#include <rove/capability.hpp>

// Synthetic single-node advice only. No host telemetry, work or power controls.
namespace rove::resource::v1 {
using Tick = std::uint64_t;
using Capacity = capability::v1::Resources;
enum class Supply { unknown, external, battery };
struct Observation {
    unsigned schema;
    Tick node, session, sequence, captured_ms, until_ms;
    Supply supply;
    std::optional<unsigned> charge_permille, remaining_s, draw_mw;
    std::optional<int> temperature_mc;
    std::optional<Capacity> available;
};
enum class Mode { unknown, foreground, limited, expanded };
enum class Reason { clock, missing, foreign, schema, stale, malformed, expired, incomplete,
                    reserve_short, no_spare, hot, draw, low_charge, short_runtime,
                    hysteresis, settling, ready };
struct Advice {
    Mode mode;
    Reason reason;
    Capacity background;
    Tick until_ms;
};

namespace detail {
// One call per observation (or explicit missing event), never count polling as evidence.
class Stream {
    Tick node, session, watermark=0, capture=0, time=0, end=0;
    Supply supply=Supply::unknown;
public:
    Stream(Tick n,Tick s):node(n),session(s) {
        if (!n || !s) throw std::invalid_argument("missing resource source identity");
    }
    std::optional<Reason> validate(Tick now,const std::optional<Observation>& sample,bool& continuous) {
        continuous=false;
        if (now<time || now>max_time) return Reason::clock;
        time=now;
        if (!sample) return Reason::missing;
        const auto& x=*sample;
        if (x.node!=node || x.session!=session) return Reason::foreign;
        if (x.schema!=1) return Reason::schema;
        if (!x.sequence || x.sequence>max_sequence || x.sequence<=watermark) return Reason::stale;
        const bool next=x.sequence==watermark+1;
        watermark=x.sequence; // Invalid payloads also consume their v1 sequence.
        if (x.captured_ms<capture || x.captured_ms>now || x.until_ms<=x.captured_ms ||
            x.until_ms>max_time || x.until_ms-x.captured_ms>1500) return Reason::malformed;
        capture=x.captured_ms;
        if (now>=x.until_ms) return Reason::expired;
        if (x.supply==Supply::unknown || !x.draw_mw || !x.temperature_mc || !x.available ||
            (x.supply==Supply::battery && (!x.charge_permille || !x.remaining_s)))
            return Reason::incomplete;
        if ((x.supply!=Supply::external && x.supply!=Supply::battery) ||
            (x.charge_permille && *x.charge_permille>1000) ||
            *x.temperature_mc < -40000 || *x.temperature_mc>125000) return Reason::malformed;
        continuous=next && supply==x.supply && now<end;
        supply=x.supply;
        end=x.until_ms;
        return {};
    }
};
} // namespace detail

// One lane models one slot and 64 KiB. Preserve two slots and 128 KiB first.
// No allocation is made. Never add budgets across successive decisions.
class Policy {
    detail::Stream stream;
    std::optional<Tick> since;
    bool enabled=false;
    Advice stop(Reason why,Tick end=0) {
        since.reset();
        enabled=false;
        return {end ? Mode::foreground : Mode::unknown,why,{0,0},end};
    }
public:
    Policy(Tick node,Tick session):stream(node,session) {}
    Advice update(Tick now,const std::optional<Observation>& sample) {
        bool continuous;
        if (auto error=stream.validate(now,sample,continuous)) return stop(*error);
        const auto& x=*sample;
        auto available=*x.available;
        if (!continuous) {
            since.reset();
            enabled=false;
        }
        if (available.slots<2 || available.kib<128) return stop(Reason::reserve_short,x.until_ms);
        unsigned free=std::min(available.slots-2,(available.kib-128)/64);
        if (!free) return stop(Reason::no_spare,x.until_ms);
        if (*x.temperature_mc>=80000) return stop(Reason::hot,x.until_ms);
        if (*x.draw_mw>=30000) return stop(Reason::draw,x.until_ms);
        const bool battery=x.supply==Supply::battery;
        if (battery && *x.charge_permille<=200) return stop(Reason::low_charge,x.until_ms);
        if (battery && *x.remaining_s<=600) return stop(Reason::short_runtime,x.until_ms);
        if (!enabled) {
            if (*x.temperature_mc>70000 || *x.draw_mw>22000 ||
                (battery && (*x.charge_permille<250 || *x.remaining_s<900)))
                return stop(Reason::hysteresis,x.until_ms);
            if (!since) since=now;
            if (x.captured_ms<*since+1000) return {Mode::foreground,Reason::settling,{0,0},x.until_ms};
            enabled=true;
        }
        const unsigned lanes=std::min(free,battery?1u:2u);
        return {lanes==2 ? Mode::expanded : Mode::limited,Reason::ready,
                {lanes,lanes*64},x.until_ms};
    }
};
} // namespace rove::resource::v1
