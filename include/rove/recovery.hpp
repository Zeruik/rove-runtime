// SPDX-License-Identifier: MIT
#pragma once
#include <rove/wire.hpp>
#include <condition_variable>
#include <mutex>

namespace rove::recovery::v1 {
using U=std::uint64_t;

// One immutable local grant per mailbox. Identifiers prevent accidental
// cross-routing. The trusted owner, not a peer, decides access.
struct Route { U session,reader,generation; };
struct Grant { Route route; U until,age,deadline; bool history=false; };
enum class Policy { backlog, changes, demand };
struct Request { Route route; U tick; };
enum class Reply : U { ok, denied, unavailable, expired };
enum Flag : U {
    skipped=1, disconnected=2, unavailable=4, late=8, changed=16,
    overflow=32, restored=64, expired=128
};
// Fixed local record, not a wire format. gap endpoints bound missing inputs.
// If the count is less than the span, do not infer individual lost inputs.
struct Receipt {
    Route route{};
    U tick{},flags{},first_skip{},last_skip{},first_gap{},last_gap{},gaps{};
    U changes{},evicted{},lost_pairs{};
};

template<Policy P>
class Inbox final {
    static constexpr bool events=P!=Policy::backlog;
public:
    static constexpr std::size_t capacity=events?2:3;
    struct Delivery {
        U tick{},sampled{};
        std::optional<Temperature> current;
        std::optional<Receipt> notice;
        std::array<wire::Frame,capacity> history{};
        std::size_t count{};
    };
private:
    const Grant grant_;
    std::mutex lock_;
    std::condition_variable ready_;
    U tick_{},seen_{},time_{},target_{},stamp_{};
    bool stopped_{},linked_{},pending_{};
    std::optional<wire::Frame> current_;
    std::array<wire::Frame,capacity> history_{};
    std::size_t size_{},peak_{};
    Receipt note_{};

    bool matches(Route r) const noexcept {
        auto k=grant_.route;
        return r.session==k.session && r.reader==k.reader && r.generation==k.generation;
    }
    void stop() {
        stopped_=true;
        current_.reset();
        history_={};
        size_=0;
        note_={};
        ready_.notify_all();
    }
    bool accept_time(U now) {
        if (stopped_ || now<time_ || now>=grant_.until) { stop(); return false; }
        time_=now;
        return true;
    }
    void retain(const wire::Frame& next,bool jump) {
        if (!grant_.history) return;
        if constexpr (events) {
            if (!jump) return;
            if (size_) { ++note_.lost_pairs; note_.evicted+=2; }
            history_[0]=*current_;
            history_[1]=next;
            size_=2;
        } else if (pending_) {
            if (size_==capacity) {
                for (std::size_t i=1;i<size_;++i) history_[i-1]=history_[i];
                --size_;
                ++note_.evicted;
            }
            history_[size_++]=*current_;
        }
        if (size_>peak_) peak_=size_;
    }
public:
    explicit Inbox(Grant g):grant_(g) {
        if (!g.route.session || !g.route.reader || !g.route.generation ||
            !g.age || !g.until || !g.deadline || g.until>max_time)
            throw std::invalid_argument("recovery grant");
    }
    void revoke() {
        std::lock_guard<std::mutex> guard(lock_);
        stop();
    }
    std::size_t peak() {
        std::lock_guard<std::mutex> guard(lock_);
        return peak_;
    }
    // The owner must pulse each tick, explicitly passing null for missing input.
    // No slow client code or blocking I/O in the writer.
    bool pulse(Route route,U tick,U capture,const wire::Frame* f) {
        std::lock_guard<std::mutex> guard(lock_);
        if (!matches(route) || stopped_) return false;
        if (tick!=tick_+1 || tick>max_sequence || (tick_ && capture<=target_) ||
            capture>=grant_.until) { stop(); return false; }
        // A receipt can be redeemed only until the next producer pulse.
        // Unread changes still participate in the existing overflow accounting.
        if constexpr (P==Policy::demand) {
            if (seen_==tick_) { history_={}; size_=0; }
        }
        if (f) {
            try {
                auto m=wire::decode(*f);
                if (m.kind!=wire::Kind::temperature || m.sample.sequence!=tick ||
                    m.sample.stamp_ns!=capture) { stop(); return false; }
                const bool jump=grant_.history && linked_ &&
                    std::abs(m.sample.celsius-wire::decode(*current_).sample.celsius)>=1;
                if (jump) { ++note_.changes; note_.flags|=changed; }
                if (!linked_ && tick_) note_.flags|=restored;
                retain(*f,jump);
                current_=*f;
                stamp_=capture;
                linked_=pending_=true;
            } catch (const std::invalid_argument&) { stop(); return false; }
        } else {
            if (!note_.gaps) note_.first_gap=tick;
            note_.last_gap=tick;
            ++note_.gaps;
            note_.flags|=disconnected;
            linked_=false;
        }
        target_=capture;
        tick_=tick;
        ready_.notify_one();
        return true;
    }

    // Synchronous, one-shot local response. Never returns current state.
    template<class Clock>
    Reply request(Request req,std::array<wire::Frame,2>& out,Clock now) {
        out={};
        std::lock_guard<std::mutex> guard(lock_);
        if constexpr (P!=Policy::demand) return Reply::denied;
        if (!matches(req.route) || !grant_.history) return Reply::denied;
        if (!accept_time(now())) return Reply::expired;
        if (seen_!=tick_ || req.tick!=seen_ || size_!=2) return Reply::unavailable;
        out[0]=history_[0];
        out[1]=history_[1];
        history_={};
        size_=0;
        return Reply::ok;
    }

    // Sample the monotonic clock inside the lock. Client rendering must
    // independently check expiry at presentation. History is never display state.
    template<class Clock>
    bool next(Route route,Delivery& out,Clock now) {
        out={};
        std::unique_lock<std::mutex> guard(lock_);
        if (!matches(route)) return false;
        ready_.wait(guard,[&]{return stopped_ || tick_!=seen_;});
        if (stopped_) return false;
        U t=now();
        if (!accept_time(t) || t<target_) { stop(); return false; }
        out.tick=tick_;
        out.sampled=t;
        if (seen_+1<tick_) {
            note_.flags|=skipped;
            note_.first_skip=seen_+1;
            note_.last_skip=tick_-1;
        }
        if (t-target_>grant_.deadline) note_.flags|=late;
        if (current_ && t-stamp_<=grant_.age)
            out.current=wire::decode(*current_).sample;
        else {
            note_.flags|=unavailable;
            if (current_) note_.flags|=expired;
        }
        if (note_.evicted) note_.flags|=overflow;
        if (note_.flags) {
            note_.route=route;
            note_.tick=tick_;
            out.notice=note_;
        }
        if constexpr (P!=Policy::demand) {
            out.count=size_;
            for (std::size_t i=0;i<size_;++i) out.history[i]=history_[i];
            history_={};
            size_=0;
        }
        note_={};
        pending_=false;
        seen_=tick_;
        return true;
    }
};
} // namespace rove::recovery::v1
