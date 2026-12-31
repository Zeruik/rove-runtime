// SPDX-License-Identifier: MIT
#pragma once
#include <rove/local_graph.hpp>

// A single batch route for this lesson. RN1 requires strictly newer captures
// per kind and a nondecreasing visibility clock. Check before taking a sequence.
namespace rove::lesson {
class BatchRoute {
    graph::v1::Route<3> route{"/lab/batch"};
    std::optional<std::uint64_t> captured;
    std::uint64_t visible = 0;

public:
    const Node& publisher() const { return route.publisher(); }
    auto descriptor(unsigned count) const { return route.descriptor(count); }
    void transition(State state) { route.transition(state); }

    std::string sample(std::uint64_t capture_ns, std::uint64_t visible_ns, int batch) {
        if (captured && capture_ns <= *captured)
            throw std::invalid_argument("capture_order");
        if (visible_ns < visible)
            throw std::invalid_argument("visibility_order");
        auto row = route.sample(capture_ns, visible_ns, batch);
        captured = capture_ns;
        visible = visible_ns;
        return row;
    }
};
} // namespace rove::lesson
