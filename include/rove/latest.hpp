// SPDX-License-Identifier: MIT
#pragma once
#include <rove/wire.hpp>
#include <condition_variable>
#include <mutex>

namespace rove::display {
// Local single-writer, single-consumer mailbox. A pulse is a scheduling
// opportunity. It conveys no reading. Never hold the lock during client work.
class Latest final {
    using U=std::uint64_t;
    std::mutex mutex_;
    std::condition_variable ready_;
    U age_, until_, pulse_{}, last_{}, stamp_{}, clock_{};
    bool closed_{};
    std::optional<Temperature> copy_;

    void stop() {
        closed_=true;
        copy_.reset();
        ready_.notify_all();
    }
    std::optional<Temperature> at(U now) {
        if (closed_ || now<clock_ || now>=until_) { stop(); return {}; }
        clock_=now;
        if (copy_ && (now<stamp_ || now-stamp_>age_)) copy_.reset();
        return copy_;
    }
public:
    Latest(U age,U until):age_(age),until_(until) {
        if (!age || !until) throw std::invalid_argument("display grant");
    }
    void revoke() {
        std::lock_guard<std::mutex> lock(mutex_);
        stop();
    }
    bool pulse(U sequence,const wire::Frame* frame) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (closed_) return false;
        if (sequence<=pulse_ || sequence>max_sequence) { stop(); return false; }
        if (frame) {
            try {
                auto packet=wire::decode(*frame);
                auto x=packet.sample;
                if (packet.kind!=wire::Kind::temperature || x.sequence!=sequence ||
                    (last_ && x.stamp_ns<=stamp_) || x.stamp_ns>=until_) {
                    stop();
                    return false;
                }
                copy_=x;
                last_=sequence;
                stamp_=x.stamp_ns;
            } catch (...) { stop(); throw; }
        }
        pulse_=sequence;
        ready_.notify_one();
        return true;
    }
    template<class Clock>
    std::optional<Temperature> read(Clock now) {
        std::lock_guard<std::mutex> lock(mutex_);
        return at(now());
    }
    // Pass a cheap monotonic clock, sampled after wakeup under the lock.
    template<class Clock>
    bool next(U& seen, U& completed, std::optional<Temperature>& value,Clock now) {
        std::unique_lock<std::mutex> lock(mutex_);
        ready_.wait(lock,[&]{return closed_ || seen!=pulse_;});
        completed=now();
        value=at(completed);
        if (closed_) return false;
        seen=pulse_;
        return true;
    }
};
} // namespace rove::display
