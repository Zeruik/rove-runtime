// SPDX-License-Identifier: MIT
#include "../examples/batch_route.hpp"
#include <iostream>

// Existing one-kind guard and a second route sharing one RN1 reader clock.
int main() {
    rove::lesson::BatchRoute batches;
    rove::graph::v1::Route<1> other("/lab/temp");
    batches.transition(rove::State::active);
    other.transition(rove::State::active);
    std::cout << batches.sample(100, 105, 41) << '\n'
              << other.sample(100, 108, 20000) << '\n'
              << batches.sample(101, 106, 42) << '\n';
    return std::cout ? 0 : 2;
}
