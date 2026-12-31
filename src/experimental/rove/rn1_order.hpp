// SPDX-License-Identifier: MIT
#pragma once
#include <rove/local_graph.hpp>
#include <array>
#include <cstdint>
#include <exception>
#include <limits>
#include <optional>
#include <string>
#include <tuple>
#include <utility>

// Opt-in C++ source contract. One serialized lab writer per RN1 stream.
// All timestamps are simulated ns. The reader owns freshness and receipts.
namespace rove::rn1_order::v1 {
using Tick = std::uint64_t;
inline constexpr char contract[] = "rn1-order/1";

enum class Status {
    emitted, unknown_time, invalid_time, capture_order, visibility_order,
    invalid_value, sequence_limit, closed, encoding_error, source_unknown
};

inline const char* label(Status status) noexcept {
    switch (status) {
    case Status::emitted: return "emitted";
    case Status::unknown_time: return "unknown_time";
    case Status::invalid_time: return "invalid_time";
    case Status::capture_order: return "capture_order";
    case Status::visibility_order: return "visibility_order";
    case Status::invalid_value: return "invalid_value";
    case Status::sequence_limit: return "sequence_limit";
    case Status::closed: return "closed";
    case Status::encoding_error: return "encoding_error";
    case Status::source_unknown: return "source_unknown";
    }
    return "source_unknown";
}

struct Offer {
    Status status;
    std::string row{}; // RN1 without LF, empty unless emitted
};

class Source {
    struct Position { Tick seq = 0, capture = 0; };
    std::array<Position, 3> last_{};
    Tick visible_ = 0;
    bool closed_ = false;
    std::tuple<std::optional<graph::v1::Route<1>>,
               std::optional<graph::v1::Route<2>>,
               std::optional<graph::v1::Route<3>>> routes_;

public:
    Source() = default;
    Source(const Source&) = delete;
    Source& operator=(const Source&) = delete;
    void close() noexcept { closed_ = true; }

    template<unsigned K>
    [[nodiscard]] Offer offer(std::optional<Tick> capture, std::optional<Tick> visible, int value) {
        static_assert(K >= 1 && K <= 3, "known RN1 kind required");
        if (closed_) return {Status::closed};
        if (!capture || !visible) return {Status::unknown_time};
        if (*visible < *capture || *visible > max_time) return {Status::invalid_time};

        auto& last = last_[K-1];
        if (last.seq && *capture <= last.capture) return {Status::capture_order};
        if (*visible < visible_) return {Status::visibility_order};
        if (last.seq >= std::numeric_limits<std::int64_t>::max()) return {Status::sequence_limit};
        const graph::v1::Scalar<K> next{last.seq + 1, *capture, value};
        if (!next.valid()) return {Status::invalid_value};

        // Only the underlying route allocates an ID. Once entered it may have
        // published even if rendering fails. Never continue an uncertain session.
        try {
            auto& route = std::get<K-1>(routes_);
            if (!route) {
                static constexpr const char* paths[]{"/lab/temp", "/lab/humidity", "/lab/batch"};
                route.emplace(paths[K-1]);
                route->transition(State::active);
            }
            auto row = route->sample(*capture, *visible, value);
            // The legacy stream formatter may inherit digit grouping from its
            // process. Check the exact decimal fields, never repair or reissue.
            const auto expected = "RN1 lab " + std::to_string(K) + " " +
                std::to_string(next.sequence) + " " + std::to_string(*capture) + " " +
                std::to_string(*visible) + " " + std::to_string(value);
            if (row != expected) {
                close();
                return {Status::encoding_error};
            }
            last = {next.sequence, *capture};
            visible_ = *visible;
            return {Status::emitted, std::move(row)};
        } catch (const std::exception&) {
            close();
            return {Status::source_unknown};
        }
    }
};
} // namespace rove::rn1_order::v1
