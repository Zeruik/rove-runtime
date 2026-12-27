// SPDX-License-Identifier: MIT
#include <rove/runtime.hpp>
#include <iostream>

int main() {
    using namespace rove;
    Runtime lab;
    const auto probe = lab.add_node("/room/probe");
    const auto display = lab.add_node("/room/display");
    const auto channel = lab.advertise(probe, "/room/temperature");
    const auto input = lab.subscribe(display, "/room/temperature", 2, Overflow::latest);
    lab.period(probe, 250);
    lab.transition(probe, State::active);
    lab.transition(display, State::active);
    SamplingJob task(4);
    while (task.state() == JobState::running) {
        const auto reading = task.step(lab.node(probe).period_ms);
        if (lab.publish(channel, reading) != Result::accepted) return 2;
    }
    while (const auto sample = lab.take(input))
        std::cout << sample->sequence << " " << sample->stamp_ns << " ns "
                  << sample->celsius << " C\n";
    std::cout << "dropped=" << lab.inbox(input).metrics().dropped << "\n";
    lab.transition(probe, State::closed);
    lab.transition(display, State::closed);
    return lab.inbox(input).metrics().dropped == 2 ? 0 : 1;
}
