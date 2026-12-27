// SPDX-License-Identifier: MIT
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace rove {
inline constexpr char version[] = "0.1.0-alpha.1";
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
using Sample = std::shared_ptr<const Temperature>;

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

class Inbox {
    std::vector<Sample> slots_;
    std::size_t head_ = 0, count_ = 0;
    Metrics stats_;
public:
    const Id node, topic;
    const Overflow overflow;
    Inbox(Id n, Id t, std::size_t depth, Overflow policy)
        : slots_(depth), node(n), topic(t), overflow(policy) {}

    std::size_t depth() const noexcept { return slots_.size(); }
    std::size_t queued() const noexcept { return count_; }
    const Metrics& metrics() const noexcept { return stats_; }
private:
    friend class Runtime;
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
struct Delivery { Id reader; Sample sample; };

// One owner thread. IDs never change or get reused during a graph's lifetime.
class Runtime {
    std::vector<Node> nodes_;
    std::vector<Topic> topics_;
    std::vector<Inbox> inboxes_;
    std::map<std::string, Id> registry_, routes_;
    std::size_t cursor_ = 0;
    bool active(Id node) const { return nodes_.at(node).state == State::active; }
public:
    Runtime() {
        nodes_.reserve(64);
        topics_.reserve(64);
        inboxes_.reserve(128);
    }
    Id add_node(const std::string& name) {
        if (!valid_name(name) || registry_.count(name) || nodes_.size() >= 64)
            throw std::invalid_argument("node_name_or_limit");
        const auto id = nodes_.size();
        nodes_.push_back({name});
        registry_.emplace(name, id);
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
        routes_.emplace(name, id);
        return id;
    }
    Id subscribe(Id reader, const std::string& name, std::size_t depth, Overflow policy) {
        if (node(reader).state == State::closed || depth < 1 || depth > 4096 ||
            inboxes_.size() >= 128)
            throw std::invalid_argument("reader_or_depth");
        const Id t = routes_.at(name);
        const Id id = inboxes_.size();
        inboxes_.emplace_back(reader, t, depth, policy);
        topics_[t].readers.push_back(id);
        return id;
    }
    Result publish(Id route, const Temperature& value) {
        auto& t = topics_.at(route);
        if (!active(t.writer)) return Result::inactive;
        if (!value.valid()) return Result::invalid;
        if (value.sequence <= t.last || value.stamp_ns < t.stamp) return Result::out_of_order;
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
        auto shared = std::make_shared<const Temperature>(value);
        for (const auto id : t.readers) {
            auto& q = inboxes_[id];
            if (active(q.node)) q.push(shared);
        }
        if (t.last) t.gaps += value.sequence - t.last - 1;
        t.last = value.sequence;
        t.stamp = value.stamp_ns;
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
    Health health(const std::string& name, std::uint64_t correlation) const {
        if (!correlation || correlation > max_sequence) throw std::invalid_argument("request_id");
        const auto it = registry_.find(name);
        if (it == registry_.end()) return {correlation, false, "not_found"};
        return {correlation, active(it->second), label(node(it->second).state)};
    }
};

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
