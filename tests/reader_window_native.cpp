// SPDX-License-Identifier: MIT
// A separate RN1 writer for reference positions only. No sensor values on this path.
#include <rove/rn1_epoch.hpp>
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main() {
    using namespace rove::rn1_epoch::v1;
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) < 0) return 2;
#endif
    Origin key{};
    Tick at{};
    unsigned count{};
    if (!(std::cin >> key.source >> key.clock >> key.epoch >> at >> count)
            || !key.valid() || !count || count > 64) return 2;
    Source writer(key);
    std::string output;
    for (unsigned i = 0; i < count; ++i) {
        Tick captured{};
        int external{};
        if (!(std::cin >> captured >> external) || external < 0 || external > 63) return 2;
        const auto ref = writer.offer<3>(key, captured, at, external);
        if (ref.state != "emitted") return 2;
        output += ref.frame;
    }
    writer.close();
    std::cin >> std::ws;
    if (!std::cin.eof()) return 2;
    std::cout << output << std::flush;
    return std::cout ? 0 : 2;
}
