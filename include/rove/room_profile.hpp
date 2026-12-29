// SPDX-License-Identifier: MIT
#pragma once
#include <rove/local_graph.hpp>

// Single owner. All times are simulation nanoseconds. No background sampling.
namespace rove::room::v1 {
struct Change {
    unsigned index, revision, old_period, old_age, period, age;
};

class Profile {
    std::array<Change, 8> history_{};
    unsigned head_ = 0;
    TypedRuntime<Temperature, MessageTraits<Temperature>, InlineStorage<Temperature>> graph;
    Id source, sink, topic;
    SamplingJob job{6};
    std::optional<graph::v1::Route<2>> humidity_;
    unsigned revision_ = 0, age_ = 8;
public:
    Profile() {
        source = graph.add_node("/lab/room");
        const auto reader = graph.add_node("/lab/reader");
        topic = graph.advertise(source, "/room/temp");
        sink = graph.subscribe(reader, "/room/temp", 1, Overflow::reject);
        graph.transition(reader, State::active);
    }
    Profile(const Profile&) = delete;
    Profile& operator=(const Profile&) = delete;
    const Node& node() const { return graph.node(source); }
    unsigned revision() const { return revision_; }
    unsigned age_ms() const { return age_; }
    std::uint64_t sequence() const { return job.progress(); }

    unsigned head() const noexcept { return head_; }
    unsigned oldest() const noexcept { return head_ > 8 ? head_-7 : 1; }
    std::optional<Change> change(unsigned index) const noexcept {
        if (index < oldest() || index > head_) return {};
        return history_[(index-1)%history_.size()];
    }

    struct Reply {
        const char* status;
        std::optional<Temperature> sample = {};
        std::uint64_t visible = 0;
        bool late = false;
        std::string humidity = {};
    };
    Reply apply(unsigned expected, const std::string& op, unsigned period=0, unsigned age=0) {
        if (expected != revision_) return {"stale_revision"};
        const auto state = node().state;
        if (state == State::closed) return {"closed"};
        if (revision_ >= 1023 && op != "CLOSE") return {"revision_limit"};
        if (op != "SET" && (period || age)) return {"arguments"};
        if (op == "SET") {
            if (state == State::active) return {"pause_required"};
            // Visibility lag reaches 8 ms. Keep simulated visibility monotonic.
            if (period < 8 || period > 60000) return {"period_ms"};
            if (!age || age > 60000) return {"max_age_ms"};
            const auto before = node().period_ms;
            graph.period(source,period);
            // Fixed storage, no fallible operation after validation and graph update.
            if (before != period || age_ != age) {
                history_[head_%history_.size()] = {head_+1,revision_+1,before,age_,period,age};
                ++head_;
            }
            age_ = age;
        } else if (op == "STEP" || op == "PAIR") {
            if (state != State::active) return {"inactive"};
            if (job.state() != JobState::running) return {"exhausted"};
            if (sequence() && bool(humidity_) != (op=="PAIR")) return {"sample_mode"};
            if (!humidity_ && op=="PAIR") {
                humidity_.emplace("/room/humidity");
                humidity_->transition(State::active);
            }
            auto next = job;
            const auto value = next.step(node().period_ms);
            if (graph.publish(topic,value) != Result::accepted) return {"refused"};
            const auto row = graph.take(sink);
            if (!row || row->sequence != value.sequence) throw std::logic_error("unknown");
            job = next;
            ++revision_;
            const unsigned lag = row->sequence == 4 ? 8 : 1;
            Reply result{"ok",row,row->stamp_ns+lag*1000000ULL,lag>=age_};
            if (humidity_) result.humidity=humidity_->sample(row->stamp_ns,result.visible,
                45000+50*static_cast<int>(row->sequence-1));
            return result;
        } else if (op == "START") {
            if (state == State::active) return {"already_active"};
            if (job.state() != JobState::running) return {"exhausted"};
            graph.transition(source,State::active);
            if (humidity_) humidity_->transition(State::active);
        } else if (op == "PAUSE") {
            if (state != State::active) return {"inactive"};
            graph.transition(source,State::paused);
            if (humidity_) humidity_->transition(State::paused);
        } else if (op == "CLOSE") {
            graph.transition(source,State::closed);
            if (humidity_) humidity_->transition(State::closed);
            job.cancel();
        } else return {"operation"};
        ++revision_;
        return {"ok"};
    }
};
} // namespace rove::room::v1
