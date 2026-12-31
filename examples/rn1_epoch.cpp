// SPDX-License-Identifier: MIT
#include <rove/rn1_epoch.hpp>
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

// This fixed synthetic example takes a numeric lab ID, then exactly one
// scoped reader clock per epoch. Only emitted observation rows go to stdout.
int main() try {
    using namespace rove::rn1_epoch::v1;
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) < 0) return 2;
#endif
    std::uint32_t id = 0;
    if (!(std::cin >> id)) return 2;
    for (std::uint32_t generation : {1u, 2u}) {
        const Origin key{id, 10 + generation, generation};
        Source writer(key);
        auto batch = [&](Tick capture, Tick visible, int number) {
            auto out = writer.offer<3>(key, capture, visible, number);
            if (out.state != "emitted") return false;
            std::cout << out.frame << std::flush;
            return bool(std::cout);
        };
        if (!batch(0, 1000000, 41)) return 2;
        Origin reader{};
        Tick now = 0;
        if (!(std::cin >> reader.source >> reader.clock >> reader.epoch >> now) ||
            now != 9000000 || writer.advance(reader, now).state != "advanced") return 2;

        const auto delayed = writer.offer<3>(key, 1000000, 7000000, 99);
        if (delayed.state != "rejected" || delayed.reason != "visibility_order" ||
            !delayed.frame.empty()) return 2;
        std::cerr << generation << ' ' << delayed.state << ' ' << delayed.reason << '\n';

        if (!batch(2000000, 10000000, 42) || !batch(11000000, 12000000, 43) ||
            !batch(12000000, 12000000, 44)) return 2;
        writer.close();
    }
    return std::cerr ? 0 : 2;
} catch (const std::exception&) {
    return 2;
}
