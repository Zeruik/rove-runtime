// SPDX-License-Identifier: MIT
#include <rove/rn1_order.hpp>
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

// Write only RN1 records to stdout. Keep rejected offers off the data stream.
int main() {
    using namespace rove::rn1_order::v1;
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) < 0) return 2;
#endif
    Source source;
    auto send = [](Offer result, Status expected = Status::emitted) {
        if (result.status != expected) {
            std::cerr << contract << " unexpected " << label(result.status) << '\n';
            return false;
        }
        if (result.status == Status::emitted) {
            std::cout << result.row << '\n' << std::flush;
            return bool(std::cout);
        }
        std::cerr << contract << ' ' << label(result.status) << '\n';
        return bool(std::cerr); // explicitly expected refusal, no row and no retry
    };

    if (!send(source.offer<3>(100, 105, 41)) ||
        !send(source.offer<1>(100, 108, 20000)) ||
        !send(source.offer<3>(101, 106, 42), Status::visibility_order) ||
        !send(source.offer<3>(102, std::nullopt, 43), Status::unknown_time) ||
        !send(source.offer<3>(103, 108, 44)) ||            // a new batch, sequence 2
        !send(source.offer<3>(104, 8000104, 45))) return 2; // reader decides expiry
    source.close();
    return 0;
}
