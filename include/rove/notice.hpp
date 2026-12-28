// SPDX-License-Identifier: MIT
#pragma once
#include <rove/wire.hpp>

namespace rove::notice::v1 {
using U = std::uint64_t;
using wire::Byte;
using Frame = std::array<Byte,72>;
enum class Kind : Byte { intent=1, notice, hint, correction, invalidate, close };
struct Event {
    Kind kind;
    Byte flag;
    std::uint32_t field;
    U generation, reference, at, target=0, expiry=0;
    double value=0, width=0;
};

inline Frame encode(const Event& e) noexcept {
    Frame f{'R','D','N','1',0,static_cast<Byte>(e.kind),e.flag,0};
    auto p=f.data();
    wire::put(p+8,e.field,4);
    wire::put(p+12,e.generation,8);
    wire::put(p+20,e.reference,8);
    wire::put(p+28,e.at,8);
    wire::put(p+36,e.target,8);
    wire::put(p+44,e.expiry,8);
    wire::put_real(p+52,e.value);
    wire::put_real(p+60,e.width);
    wire::put(p+68,wire::crc(p,68),4);
    return f;
}

// A separate state per pipe. Any malformed or out-of-order input poisons it.
class Stream {
    U cap_, used_{}, clock_{}, last_notice_{}, last_hint_{}, latest_{};
    U observed_{}, capture_{};
    bool allow_hints_;
    Event intent_{}, pending_{};
    bool waiting_{}, closed_{}, failed_{};

    static bool zero(double x) noexcept { return x==0 && !std::signbit(x); }
    bool accept(const Event& e) noexcept {
        if (closed_ || failed_ || e.at<clock_ || e.at>max_time || e.expiry>max_time ||
            e.target>max_time || !std::isfinite(e.value) || !std::isfinite(e.width) ||
            e.width<0 || std::signbit(e.width) || e.flag>1) return false;
        if (!used_) {
            if (e.kind!=Kind::intent || !e.generation || !e.target || e.expiry<=e.at ||
                e.reference<144 || e.reference>cap_ || (e.flag && !allow_hints_) || e.value<0 || std::signbit(e.value) ||
                (e.flag ? e.width<=0 : !zero(e.width))) return false;
            cap_=e.reference;
            intent_=e;
        } else {
            if (e.field!=intent_.field || e.generation!=intent_.generation ||
                !room(e.kind) || (e.kind!=Kind::close && e.flag)) return false;
            const bool blank=!e.expiry && zero(e.width);
            if (waiting_) {
                if (e.reference!=pending_.reference || e.target!=pending_.target || !blank ||
                    e.at>intent_.expiry) return false;
                if (e.kind==Kind::correction) {
                    if (e.at<e.target || e.at>=pending_.expiry) return false;
                    latest_=observed_=e.reference+1;
                    capture_=e.target;
                } else if (e.kind!=Kind::invalidate || !zero(e.value)) return false;
                waiting_=false;
            } else if (e.kind==Kind::close) {
                if (e.reference || e.target || !blank || !zero(e.value) ||
                    (e.flag ? e.at!=intent_.expiry : e.at>=intent_.expiry)) return false;
                closed_=true;
            } else {
                if (e.at>=intent_.expiry || !e.reference || e.reference<latest_ ||
                    e.reference>max_sequence) return false;
                if (e.kind==Kind::notice) {
                    if (!blank || !zero(e.value) || e.reference<=last_notice_ ||
                        e.target>e.at || e.at-e.target>intent_.target) return false;
                    if (observed_ && (e.reference==observed_ ? e.target!=capture_ : e.target<=capture_))
                        return false;
                    last_notice_=observed_=e.reference;
                    capture_=e.target;
                } else if (e.kind==Kind::hint) {
                    if (!intent_.flag || e.reference<=last_hint_ || e.reference>=max_sequence ||
                        e.target<=e.at || e.expiry<=e.target || e.expiry>intent_.expiry ||
                        e.width>intent_.width || e.target-e.at>intent_.target ||
                        (observed_==e.reference && e.target-capture_>intent_.target)) return false;
                    pending_=e;
                    waiting_=true;
                    last_hint_=e.reference;
                } else return false;
                latest_=e.reference;
            }
        }
        used_+=72;
        clock_=e.at;
        return true;
    }
public:
    // The local ceiling is independent of the peer's intent.
    explicit Stream(U cap,bool allow_hints=false) noexcept : cap_(cap),allow_hints_(allow_hints) {}
    U bytes() const noexcept { return used_; }
    bool room(Kind k) const noexcept {
        if (failed_ || closed_) return false;
        if (!used_) return k==Kind::intent && cap_>=144;
        if (waiting_) return (k==Kind::invalidate || k==Kind::correction) && cap_-used_>=144;
        if (k==Kind::close) return cap_-used_>=72;
        if (k==Kind::hint) return intent_.flag && cap_-used_>=216;
        return k==Kind::notice && cap_-used_>=144;
    }
    std::optional<Event> consume(const Frame& f) noexcept {
        const auto p=f.data();
        if (!failed_ && !std::memcmp(p,"RDN1",4) && !p[4] && !p[7] &&
            wire::get(p+68,4)==wire::crc(p,68)) {
            Event e{static_cast<Kind>(p[5]),p[6],static_cast<std::uint32_t>(wire::get(p+8,4)),
                    wire::get(p+12,8),wire::get(p+20,8),wire::get(p+28,8),
                    wire::get(p+36,8),wire::get(p+44,8),wire::get_real(p+52),wire::get_real(p+60)};
            if (accept(e)) return e;
        }
        failed_=true;
        return {};
    }
    bool complete() const noexcept { return closed_ && !failed_; }
};
} // namespace rove::notice::v1
