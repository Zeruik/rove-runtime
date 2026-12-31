// SPDX-License-Identifier: MIT
#include "../examples/batch_route.hpp"
#include <iostream>

// Emit both original counterexamples, then the lesson's pre-publication check.
// The test reader normalizes line endings for this diagnostic only.
int main() {
    using rove::State;
    for (bool backwards : {false, true}) {
        rove::graph::v1::Route<3> direct("/lab/batch");
        direct.transition(State::active);
        std::cout << direct.sample(100, 105, 41) << '\n';
        std::cout << direct.sample(backwards ? 101 : 100, backwards ? 104 : 106, 42) << '\n';
    }
    rove::lesson::BatchRoute checked;
    checked.transition(State::active);
    std::cout << checked.sample(100, 105, 41) << '\n';
    auto refuse = [&](unsigned capture, unsigned visible) {
        try {
            checked.sample(capture, visible, 42);
        } catch (const std::logic_error& e) {
            std::cout << e.what() << '\n';
            return;
        }
        throw std::runtime_error("unexpected admission");
    };
    refuse(100, 106); // same capture
    refuse(101, 104); // visible time went back
    refuse(110, 106); // visible before capture, rejected by the underlying route
    // A separate valid sample can share a visibility time. No sequence was spent.
    std::cout << checked.sample(101, 105, 43) << '\n';
    return std::cout ? 0 : 2;
}
