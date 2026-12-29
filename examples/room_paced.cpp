// SPDX-License-Identifier: MIT
// Finite synthetic RGD1 publisher. No devices or network.
#include <rove/local_graph.hpp>
#include <iostream>
#include <thread>
#include <chrono>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main() try {
    using namespace rove::graph::v1;
    using rove::State;
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) < 0 ||
        _setmode(_fileno(stdout), _O_BINARY) < 0) return 2;
#endif
    Route<1> temp("/room/temp");
    Route<2> rh("/room/humidity");
    Stream stream(std::cout);
    stream.write("RGD1 /lab/source configured sim_ns 2");
    stream.write(temp.descriptor(6));
    stream.write(rh.descriptor(3));
    char line[24]{};
    if (!std::cin.getline(line, sizeof line) || std::cin.eof()) return 2;
    const std::string grant(line, static_cast<std::size_t>(std::cin.gcount()-1));
    if (grant == "LIST") return 0;
    if (grant != "RECORD RN1") return 2;

    temp.transition(State::active);
    rh.transition(State::active);
    stream.write("STATE 1 active 0");
    constexpr U ms = 1000000;
    for (int i = 0; i < 6; ++i) {
        // Independent pacing only. No downstream receipt or restart signal.
        if (i) std::this_thread::sleep_for(std::chrono::milliseconds(500));
        const U t = i * 10 * ms;
        // Sequence 4 reaches the exclusive 8 ms age limit exactly.
        stream.write(temp.sample(t, t + (i == 3 ? 8 : 1) * ms, 21000 + i * 100));
        if (i % 2 == 0) stream.write(rh.sample(t, t + ms, 45000 + i * 50));
    }
    temp.transition(State::closed);
    rh.transition(State::closed);
    stream.write("STATE 2 closed 52000000");
    stream.seal();
    return std::cout ? 0 : 2;
} catch (const std::exception&) { return 2; }
