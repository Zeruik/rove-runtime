// SPDX-License-Identifier: MIT
#pragma once
#include <rove/display.hpp>
#include <rove/notice.hpp>

// Fixed indoor example. One local owner and a separate session per reader.
// The recorder is upstream. Only send=true permits an RVF1 copy on this route.
namespace rove::room {
using namespace notice::v1;
constexpr U ms=1000000, step=100*ms, age=350*ms, lease=2100*ms, cap=936;
constexpr double tolerance=0.25;
struct Decision {
    bool send{};
    const char* reason="unavailable";
    std::optional<display::Observation> shown;
};

class Session final {
    display::Panel<1,1> panel_{step};
    display::Panel<1,1>::Ticket ticket_;
    const U budget_;
    const bool velocity_, fallback_;
    Stream stream_;
    std::array<Frame,cap/72> frames_{};
    U clock_{}, pairs_{};
    bool ended_{}, probe_{}, stopped_{};
    std::optional<display::Observation> shown_, previous_;
    std::optional<display::Hint> pending_;

    void emit(Event e) {
        auto f=encode(e);
        auto i=stream_.bytes()/72;
        if (i>=frames_.size() || !stream_.consume(f))
            throw std::logic_error("room protocol");
        frames_[i]=f;
    }
    void invalidate() {
        if (pending_) {
            emit({Kind::invalidate,0,0,1,pending_->source,clock_,pending_->target});
            pending_.reset();
        }
    }
    void close() {
        invalidate();
        if (!stream_.complete())
            emit({Kind::close,static_cast<Byte>(clock_==lease),0,1,0,clock_});
        shown_.reset();
        previous_.reset();
    }
    bool advance(U now) {
        if (ended_) return false;
        if (now<clock_ || now>=lease) {
            if (now>=lease) clock_=lease;
            cancel();
            return false;
        }
        clock_=now;
        if (!panel_.advance(now)) { cancel(); return false; }
        if (shown_ && now-shown_->capture>age) shown_.reset();
        if (pending_ && now>=pending_->expiry) invalidate();
        return true;
    }
    Decision gap() {
        panel_.gap(0);
        invalidate();
        previous_.reset();
        probe_=false;
        return {false,shown_ ? "display gap | hold last fresh measurement" :
                               "display gap | unavailable",shown_};
    }
public:
    explicit Session(U budget=cap,bool velocity=false,bool allow_ordinary=false)
        : ticket_(panel_.subscribe({0,age,velocity,tolerance},
                  {0,lease,age,velocity,tolerance}).value()),
          budget_(budget),velocity_(velocity),fallback_(allow_ordinary),stream_(cap,velocity) {
        if (budget<144 || budget>cap) throw std::invalid_argument("room budget");
        emit({Kind::intent,static_cast<Byte>(velocity),0,1,budget,0,age,lease,
              tolerance,velocity?tolerance:0});
    }
    void cancel() {
        if (ended_) return;
        close();
        panel_.revoke(ticket_);
        ended_=true;
    }
    U bytes() const noexcept { return stream_.bytes(); }
    bool complete() const noexcept { return stream_.complete(); }
    const Frame& frame(std::size_t i) const {
        if (i>=bytes()/72) throw std::out_of_range("room frame");
        return frames_[i];
    }
    // Timers must advance even when no input arrives. A hint is never a reading.
    std::optional<display::Observation> read(U now) {
        return advance(now) ? shown_ : std::nullopt;
    }
    Decision disconnect(U now) { return advance(now) ? gap() : Decision{}; }
    Decision observe(display::Observation x) {
        if (!advance(x.visible)) return {};
        if (!panel_.observe(x) || !panel_.read(ticket_)) return gap();
        if (previous_ && (previous_->sequence+1!=x.sequence || x.capture-previous_->capture!=step)) {
            invalidate();
            previous_.reset();
            probe_=false;
        }
        if (pending_) {
            const double residual=x.value-pending_->estimate;
            if (std::isfinite(residual)) {
                emit({Kind::correction,0,0,1,pending_->source,clock_,pending_->target,0,residual});
                pending_.reset();
                stopped_=std::abs(residual)>tolerance;
            } else { invalidate(); stopped_=true; }
        }
        const bool jump=previous_ && std::abs(x.value-previous_->value)>=1;
        const bool required=!previous_ || !shown_ || jump ||
                            std::abs(x.value-shown_->value)>=tolerance;
        const char* why=stopped_ ? "miss | hints disabled" : "hold";
        if (required && !stream_.complete() && !stream_.room(Kind::notice)) {
            close(); // No obsolete value can survive a failed mandatory delivery.
            if (!fallback_) {
                cancel();
                return {false,"notice budget exhausted | unavailable",{}};
            }
        }
        if (stream_.complete()) {
            shown_=x;
            return {true,"notice budget exhausted | ordinary observation",shown_};
        }
        if (required) {
            emit({Kind::notice,0,0,1,x.sequence,clock_,x.capture});
            if (!stopped_) why=!previous_ ? "first or reconnected" :
                               jump ? "critical change" : !shown_ ? "freshness refresh" : "delta";
            shown_=x;
        }
        // At most one probe per connected stretch and <= 1/3 of control bytes.
        // Reserve settlement, one more mandatory notice and final close.
        if (velocity_ && !probe_ && !stopped_ && previous_ && pairs_<budget_/432 &&
            budget_-bytes()>=4*72 && x.value!=previous_->value &&
            std::abs(x.value-previous_->value)<=tolerance && x.capture+step+45*ms<=lease) {
            display::Hint h{0,x.sequence,clock_,x.capture+step,x.capture+step+45*ms,
                            x.value+(x.value-previous_->value),tolerance,1};
            if (panel_.offer(ticket_,h)) {
                emit({Kind::hint,0,0,1,x.sequence,clock_,h.target,h.expiry,h.estimate,h.width});
                pending_=h;
                ++pairs_;
                probe_=true;
                why="velocity | settlement reserved";
            }
        }
        previous_=x;
        return {required,why,shown_};
    }
};
} // namespace rove::room
