// SPDX-License-Identifier: MIT
// Three software batch markers. Times are synthetic nanoseconds.
#include "batch_route.hpp"
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main() try {
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) < 0 || _setmode(_fileno(stdin), _O_BINARY) < 0)
        return 2;
#endif
    rove::lesson::BatchRoute source;
    rove::graph::v1::Stream output(std::cout);
    const auto& node = source.publisher();
    output.write("RGD1 " + node.name + " " + rove::label(node.state) + " sim_ns 1");
    output.write(source.descriptor(3));

    char request[24]{};
    if (!std::cin.getline(request, sizeof request)) return 2;
    if (std::string(request) == "LIST") return 0;
    if (std::string(request) != "RECORD RN1") return 2;

    constexpr std::uint64_t ms = 1'000'000;
    source.transition(rove::State::active);
    output.write("STATE 1 active 0");
    output.write(source.sample(0,       1*ms, 41));
    output.write(source.sample(10*ms,  18*ms, 42));
    output.write(source.sample(20*ms,  22*ms, 43));
    source.transition(rove::State::closed);
    output.write("STATE 2 closed 23000000");
    output.seal();
    return std::cout ? 0 : 2;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
