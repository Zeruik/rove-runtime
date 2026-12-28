// SPDX-License-Identifier: MIT
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <memory>
#include <optional>
#include <type_traits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace rove {
inline constexpr char version[] = "0.1.0-alpha.4";
inline constexpr unsigned api_version = 0;
inline constexpr auto max_time = std::uint64_t{0x7fffffffffffffffULL};
inline constexpr auto max_sequence = std::uint64_t{0xfffffffffffffffeULL};
using Id = std::size_t;

struct Temperature {
    std::uint64_t sequence;
    std::uint64_t stamp_ns;
    double celsius;
    double variance;

    bool valid() const noexcept {
        return sequence > 0 && sequence <= max_sequence && stamp_ns <= max_time &&
               std::isfinite(celsius) && celsius >= -273.15 && celsius <= 10000.0 &&
               std::isfinite(variance) && variance >= 0.0 && variance <= 1.0e12;
    }
};
// A graph owns exactly one C++ payload type. No implicit wire support is added.
template<class T> struct MessageTraits {
    static bool valid(const T& v) noexcept { return v.valid(); }
    static std::uint64_t sequence(const T& v) noexcept { return v.sequence; }
    static std::uint64_t stamp_ns(const T& v) noexcept { return v.stamp_ns; }
};

template<class T> struct SharedStorage {
    using Sample = std::shared_ptr<const T>;
    static Sample capture(const T& v) { return std::make_shared<const T>(v); }
};

// Small, self-contained payloads only. Each reader gets a private snapshot.
template<class T> struct InlineStorage {
    static_assert(std::is_trivially_copyable_v<T> && sizeof(T) <= 64 &&
                  std::is_nothrow_copy_constructible_v<T> &&
                  std::is_nothrow_copy_assignable_v<T>, "small plain values only");
    using Sample = std::optional<T>;
    static Sample capture(const T& v) noexcept { return v; }
};
using Sample = SharedStorage<Temperature>::Sample;
template<class T, class Traits = MessageTraits<T>, class Storage = SharedStorage<T>>
class TypedRuntime;

class SimClock {
    std::uint64_t now_ = 0;
public:
    std::uint64_t now() const noexcept { return now_; }
    void advance(std::uint64_t delta) {
        if (delta > max_time - now_) throw std::range_error("clock_overflow");
        now_ += delta;
    }
};

inline bool valid_name(const std::string& path) noexcept {
    if (path.empty() || path.size() > 96 || path.front() != '/') return false;
    bool first = true;
    for (std::size_t i = 1; i < path.size(); ++i) {
        const char c = path[i];
        if (c == '/') {
            if (first) return false;
            first = true;
        } else {
            const bool letter = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
            if (!letter && c != '_' && (first || c < '0' || c > '9')) return false;
            first = false;
        }
    }
    return !first;
}

enum class State { configured, active, paused, closed };
enum class Overflow { latest, reject };
enum class Result { accepted, inactive, invalid, out_of_order, full, no_reader };

inline const char* label(State s) noexcept {
    switch (s) {
        case State::configured: return "configured";
        case State::active: return "active";
        case State::paused: return "paused";
        case State::closed: return "closed";
    }
    return "unknown";
}

struct Node {
    std::string name;
    State state = State::configured;
    // The sole alpha parameter is a validated simulation tick interval.
    std::uint32_t period_ms = 100;
};

struct Metrics {
    std::uint64_t enqueued = 0, delivered = 0, dropped = 0, rejected = 0;
    std::size_t high_water = 0;
};

template<class Storage>
class TypedInbox {
    using Sample = typename Storage::Sample;
    std::vector<Sample> slots_;
    std::size_t head_ = 0, count_ = 0;
    Metrics stats_;
    bool display_ = false;
public:
    const Id node, topic;
    const Overflow overflow;
    TypedInbox(Id n, Id t, std::size_t depth, Overflow policy)
        : slots_(depth), node(n), topic(t), overflow(policy) {}

    std::size_t depth() const noexcept { return slots_.size(); }
    std::size_t queued() const noexcept { return count_; }
    const Metrics& metrics() const noexcept { return stats_; }
private:
    template<class, class, class> friend class TypedRuntime;
    bool blocked() const noexcept { return count_ == depth() && overflow == Overflow::reject; }
    void push(const Sample& sample) noexcept {
        if (count_ == depth()) {
            head_ = (head_ + 1) % depth();
            --count_;
            ++stats_.dropped;
        }
        slots_[(head_ + count_) % depth()] = sample;
        ++count_;
        ++stats_.enqueued;
        stats_.high_water = std::max(count_, stats_.high_water);
    }
    Sample pop() noexcept {
        if (!count_) return {};
        auto sample = std::move(slots_[head_]);
        slots_[head_].reset();
        head_ = (head_ + 1) % depth();
        --count_;
        ++stats_.delivered;
        return sample;
    }
    void clear() noexcept {
        for (auto& slot : slots_) slot.reset();
        stats_.dropped += count_;
        count_ = head_ = 0;
    }
};

struct Topic {
    std::string name;
    Id writer;
    std::uint64_t last = 0, stamp = 0, accepted = 0, rejected = 0, gaps = 0;
    std::vector<Id> readers;
};
struct Health {
    std::uint64_t request;
    bool success;
    std::string message;
};
template<class S>
struct TypedDelivery { Id reader; S sample; };
using Inbox = TypedInbox<SharedStorage<Temperature>>;
using Delivery = TypedDelivery<Sample>;

// One owner thread. IDs never change or get reused during a graph's lifetime.
template<class T, class Traits, class Storage>
class TypedRuntime {
public:
    using Sample = typename Storage::Sample;
    using Inbox = TypedInbox<Storage>;
    using Delivery = TypedDelivery<Sample>;
    static_assert(std::is_nothrow_copy_assignable_v<Sample> &&
                  std::is_nothrow_move_constructible_v<Sample> &&
                  std::is_nothrow_move_assignable_v<Sample>, "queue commit must not throw");
private:
    std::vector<Node> nodes_;
    std::vector<Topic> topics_;
    std::vector<Inbox> inboxes_;
    std::map<std::string, Id> registry_, routes_;
    std::size_t cursor_ = 0;
    bool active(Id node) const { return nodes_.at(node).state == State::active; }
public:
    TypedRuntime() {
        nodes_.reserve(64);
        topics_.reserve(64);
        inboxes_.reserve(128);
    }
    Id add_node(const std::string& name) {
        if (!valid_name(name) || registry_.count(name) || nodes_.size() >= 64)
            throw std::invalid_argument("node_name_or_limit");
        const auto id = nodes_.size();
        nodes_.push_back({name});
        try {
            registry_.emplace(name, id);
        } catch (...) {
            nodes_.pop_back();
            throw;
        }
        return id;
    }
    Id discover(const std::string& name) const { return registry_.at(name); }
    const Node& node(Id id) const { return nodes_.at(id); }
    const Inbox& inbox(Id id) const { return inboxes_.at(id); }
    const Topic& topic(Id id) const { return topics_.at(id); }
    std::size_t node_count() const noexcept { return nodes_.size(); }
    std::size_t topic_count() const noexcept { return topics_.size(); }
    std::size_t reader_count() const noexcept { return inboxes_.size(); }

    void period(Id id, std::uint32_t ms) {
        auto& n = nodes_.at(id);
        if (n.state == State::closed || ms == 0 || ms > 60000)
            throw std::invalid_argument("period_ms");
        n.period_ms = ms;
    }
    void transition(Id id, State target) {
        auto& state = nodes_.at(id).state;
        const bool ok = (target == State::active &&
                         (state == State::configured || state == State::paused)) ||
                        (target == State::paused && state == State::active) ||
                        (target == State::closed && state != State::closed);
        if (!ok) throw std::logic_error("bad_transition");
        state = target;
        if (target == State::closed)
            for (auto& q : inboxes_) if (q.node == id) q.clear();
    }
    Id advertise(Id writer, const std::string& name) {
        if (node(writer).state == State::closed || !valid_name(name) ||
            routes_.count(name) || topics_.size() >= 64)
            throw std::invalid_argument("topic_name_or_limit");
        const Id id = topics_.size();
        topics_.push_back({name, writer, 0, 0, 0, 0, 0, {}});
        try {
            routes_.emplace(name, id);
        } catch (...) {
            topics_.pop_back();
            throw;
        }
        return id;
    }
    Id subscribe(Id reader, const std::string& name, std::size_t depth, Overflow policy) {
        if (policy != Overflow::latest && policy != Overflow::reject)
            throw std::invalid_argument("overflow_policy");
        if (node(reader).state == State::closed || depth < 1 || depth > 4096 ||
            inboxes_.size() >= 128)
            throw std::invalid_argument("reader_or_depth");
        const Id t = routes_.at(name);
        const Id id = inboxes_.size();
        inboxes_.emplace_back(reader, t, depth, policy);
        try {
            topics_[t].readers.push_back(id);
        } catch (...) {
            // Registration did not commit. Keep the ID available for retry.
            inboxes_.pop_back();
            throw;
        }
        return id;
    }
    // Only this opt-in path makes a queue eligible for explicit discard.
    Id subscribe_display(Id reader, const std::string& name, std::size_t depth, Overflow policy) {
        const auto id = subscribe(reader, name, depth, policy);
        inboxes_[id].display_ = true;
        return id;
    }
    // Explicitly abandon one paused subscription's backlog. No implicit flush on resume.
    [[nodiscard]] std::size_t discard_paused(Id reader) {
        auto& q = inboxes_.at(reader);
        if (node(q.node).state != State::paused) throw std::logic_error("reader_not_paused");
        if (!q.display_) throw std::logic_error("protected_subscription");
        const auto pending = q.queued();
        if (pending) q.clear();
        return pending;
    }
    Result publish(Id route, const T& value) {
        auto& t = topics_.at(route);
        if (!active(t.writer)) return Result::inactive;
        if (!Traits::valid(value)) return Result::invalid;
        const std::uint64_t seq = Traits::sequence(value), ns = Traits::stamp_ns(value);
        if (!seq || seq > max_sequence || ns > max_time) return Result::invalid;
        if (seq <= t.last || ns < t.stamp) return Result::out_of_order;
        bool found = false, blocked = false;
        for (const auto id : t.readers) {
            auto& q = inboxes_[id];
            if (!active(q.node)) continue;
            found = true;
            if (q.blocked()) { blocked = true; ++q.stats_.rejected; }
        }
        if (!found) return Result::no_reader;
        // Refuse the whole fan-out before any mutation of reader queues.
        if (blocked) { ++t.rejected; return Result::full; }
        const auto snapshot = Storage::capture(value);
        for (const auto id : t.readers) {
            auto& q = inboxes_[id];
            if (active(q.node)) q.push(snapshot);
        }
        if (t.last) t.gaps += seq - t.last - 1;
        t.last = seq;
        t.stamp = ns;
        ++t.accepted;
        return Result::accepted;
    }
    Sample take(Id id) {
        auto& q = inboxes_.at(id);
        return active(q.node) ? q.pop() : Sample{};
    }
    Delivery next() {
        for (std::size_t i = 0; i < inboxes_.size(); ++i) {
            const auto id = cursor_;
            cursor_ = (cursor_ + 1) % inboxes_.size();
            if (auto sample = take(id)) return {id, std::move(sample)};
        }
        return {0, {}};
    }
    // Bounded caller storage. Apply the same round-robin step for each delivery.
    template<std::size_t N>
    std::size_t next_batch(std::array<Delivery, N>& out) {
        static_assert(N > 0 && N <= 4096, "batch must contain 1..4096 slots");
        std::size_t used = 0;
        for (; used < N; ++used) {
            auto d = next();
            if (!d.sample) break;
            out[used] = std::move(d);
        }
        return used;
    }
    Health health(const std::string& name, std::uint64_t correlation) const {
        if (!correlation || correlation > max_sequence) throw std::invalid_argument("request_id");
        const auto it = registry_.find(name);
        if (it == registry_.end()) return {correlation, false, "not_found"};
        return {correlation, active(it->second), label(node(it->second).state)};
    }
};

using Runtime = TypedRuntime<Temperature>;
using InlineRuntime = TypedRuntime<Temperature, MessageTraits<Temperature>, InlineStorage<Temperature>>;

enum class JobState { running, completed, cancelled };

class SamplingJob {
    std::uint64_t total_, done_ = 0;
    JobState state_ = JobState::running;
    SimClock clock_;
public:
    explicit SamplingJob(std::uint64_t count) : total_(count) {
        if (!count || count > 100000) throw std::invalid_argument("count");
    }
    std::uint64_t progress() const noexcept { return done_; }
    JobState state() const noexcept { return state_; }
    void cancel() noexcept {
        if (state_ == JobState::running) state_ = JobState::cancelled;
    }
    Temperature step(std::uint32_t ms) {
        if (state_ != JobState::running) throw std::logic_error("job_terminal");
        if (!ms || ms > 60000) throw std::invalid_argument("period_ms");
        clock_.advance(std::uint64_t(ms) * 1000000);
        ++done_;
        // Deterministic triangular excursion, 20..24 C, for a virtual room.
        const auto phase = (done_ - 1) % 40;
        const auto ramp = phase <= 20 ? phase : 40 - phase;
        if (done_ == total_) state_ = JobState::completed;
        return {done_, clock_.now(), 20.0 + double(ramp) / 5.0, 0.04};
    }
};
} // namespace rove
