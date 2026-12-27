// SPDX-License-Identifier: MIT
#pragma once
#include <rove/runtime.hpp>

namespace rove {
// A dimensionless, discrete teaching model. Each step represents one simulated
// second. It is deliberately decoupled from host pacing and from any equipment.
class Greenhouse {
    double air_ = 20.4;
    std::uint32_t seed_ = 7;
public:
    Temperature observe(Temperature tick) {
        const auto n = (tick.sequence - 1) % 180;
        const double sky = n < 17 ? 0.9 : n < 63 ? 6.8 : n < 91 ? 1.8 :
                           n < 137 ? 5.3 : n < 153 ? 3.5 : 0.3;
        const double shade = (n >= 42 && n <= 49) || (n >= 112 && n <= 115) ? 1.6 : 0.0;
        air_ += (19.6 + sky - shade - air_) * 0.067;
        seed_ = seed_ * 1664525u + 1013904223u;
        const double noise = (double(seed_ >> 24) - 127.5) / 1800.0;
        tick.celsius = std::round((air_ + noise) * 100.0) / 100.0;
        tick.variance = 0.0017;
        return tick;
    }
};
} // namespace rove
