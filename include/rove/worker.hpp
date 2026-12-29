// SPDX-License-Identifier: MIT
#pragma once
#include "delivery.hpp"
#include <chrono>
#include <mutex>

namespace rove::delivery::v1 {
enum class Offer { accepted, busy, invalid, closed };

// One fixed authorization per instance. The producer never waits for a reader.
// Destroy only after joining all users. Payload traits must be bounded and non-reentrant.
template<class T, std::size_t Depth, std::size_t Requests>
class WorkerInbox final {
public:
    using Clock = std::chrono::steady_clock;
private:
    using Store = Channel<T,1,Depth>;
    const Clock::time_point origin;
    const Grant grant;
    std::mutex gate;
    Store store;
    typename Store::Ticket ticket;
    std::size_t remaining{};
    bool closed{};
    static_assert(std::is_trivially_copyable_v<T> && sizeof(T)<=256);
public:
    explicit WorkerInbox(Grant g, Clock::time_point start=Clock::now())
        :origin(start), grant(g) {
        if (start>Clock::now() || g.hints || !(ticket=store.subscribe(g,now())))
            throw std::invalid_argument("worker_grant");
    }
    Time now() const {
        return static_cast<Time>(std::chrono::duration_cast<std::chrono::nanoseconds>(
            Clock::now()-origin).count());
    }
    Offer offer(const T& value) {
        std::unique_lock<std::mutex> lock(gate,std::try_to_lock);
        if (!lock) return Offer::busy;
        const Time at=now();
        if (closed || at>=grant.lease_until) return Offer::closed;
        if (!store.publish(value,at)) return Offer::invalid;
        remaining=Requests;
        return Offer::accepted;
    }
    Receipt<T> read() {
        std::lock_guard<std::mutex> lock(gate);
        return store.read(ticket,now());
    }
    bool fresh(Time sequence) {
        std::lock_guard<std::mutex> lock(gate);
        return store.fresh(ticket,sequence,now());
    }
    Receipt<T> recover(Time sequence) {
        std::lock_guard<std::mutex> lock(gate);
        const Time at=now();
        if (closed || !grant.history || at>=grant.lease_until) return {Code::denied};
        if (!remaining) return {Code::limited};
        --remaining;
        return store.recover(ticket,sequence,at);
    }
    bool cancel() {
        std::lock_guard<std::mutex> lock(gate);
        if (closed) return false;
        closed=true;
        remaining=0;
        return store.cancel(ticket);
    }
};
} // namespace rove::delivery::v1
