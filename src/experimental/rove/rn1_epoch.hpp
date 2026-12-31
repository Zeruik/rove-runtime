// SPDX-License-Identifier: MIT
#pragma once
#include <rove/rn1_order.hpp>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>

// Trusted lab only. One immutable origin per ordered writer. No clock conversion.
namespace rove::rn1_epoch::v1 {
using Tick = rn1_order::v1::Tick;

struct Origin {
    std::uint32_t source, clock, epoch;

    bool valid() const noexcept {
        constexpr auto limit = 0x7fffffffU;
        return source && source <= limit && clock && clock <= limit && epoch && epoch <= limit;
    }

    bool operator==(const Origin& other) const noexcept {
        return source == other.source && clock == other.clock && epoch == other.epoch;
    }
};

struct Reply {
    std::string_view state, reason;
    std::string frame{}; // includes LF only on success
};

class Source {
    const Origin origin_;
    const std::string prefix_;
    rn1_order::v1::Source ordered_;
    Tick floor_ = 0;
    bool closed_ = false;
    bool floor_known_ = true;

    std::optional<Reply> refuse(std::optional<Origin> from) const {
        if (closed_) return Reply{"rejected", "closed"};
        if (!from) return Reply{"unknown", "origin_missing"};
        if (!from->valid() || !(*from == origin_)) return Reply{"rejected", "wrong_origin"};
        return std::nullopt;
    }

public:
    explicit Source(Origin key)
        : origin_(key), prefix_("RNE1 " + std::to_string(key.source) + " " +
              std::to_string(key.clock) + " " + std::to_string(key.epoch) + " ") {
        if (!key.valid()) throw std::invalid_argument("origin");
    }

    void close() noexcept {
        closed_ = true;
        ordered_.close();
    }

    // Only use the matching reader's reported progress in simulation ns.
    [[nodiscard]] Reply advance(std::optional<Origin> from, std::optional<Tick> now) {
        if (auto error = refuse(from)) return *error;
        floor_known_ = false;
        if (!now) return {"unknown", "time_missing"};
        if (*now > max_time) return {"rejected", "invalid_time"};
        if (*now < floor_) return {"rejected", "visibility_order"};
        floor_ = *now;
        floor_known_ = true;
        return {"advanced", "floor"};
    }

    template<unsigned K>
    [[nodiscard]] Reply offer(std::optional<Origin> from, std::optional<Tick> capture,
                              std::optional<Tick> visible, int value) {
        if (auto error = refuse(from)) return *error;
        if (!floor_known_ || !capture || !visible) return {"unknown", "time_missing"};
        if (*visible < *capture || *visible > max_time) return {"rejected", "invalid_time"};
        if (*visible < floor_) return {"rejected", "visibility_order"};
        using S = rn1_order::v1::Status;
        auto row = ordered_.offer<K>(capture, visible, value);
        if (row.status != S::emitted) {
            if (row.status == S::source_unknown || row.status == S::encoding_error) close();
            return {row.status == S::source_unknown ? "unknown" : "rejected",
                    rn1_order::v1::label(row.status)};
        }
        try {
            auto frame = prefix_ + row.row + "\n";
            floor_ = *visible;
            return {"emitted", "row", std::move(frame)};
        } catch (const std::exception&) {
            close(); // the underlying writer has already spent an ID
            return {"unknown", "source_unknown"};
        }
    }
};
} // namespace rove::rn1_epoch::v1
