// SPDX-License-Identifier: MIT
#include <rove/rn1_order.hpp>
#include <iostream>
#include <stdexcept>

using rove::rn1_order::v1::Source;

void write(rove::rn1_order::v1::Offer result) {
    if (result.status != rove::rn1_order::v1::Status::emitted)
        throw std::runtime_error("unexpected refusal");
    std::cout << result.row << '\n';
}

int main() {
    // This first producer has no input for the reader's explicit advance to 9 ms.
    Source single;
    write(single.offer<3>(0, 1000000, 41));
    write(single.offer<3>(1000000, 7000000, 99));
    single.close();

    // Two independently opened writers. The observer knows the order of this
    // test, but the original RN1 lines carry neither a clock ID nor an epoch.
    for (int run = 0; run < 2; ++run) {
        Source writer;
        write(writer.offer<3>(0, 1000000, 41));
        write(writer.offer<3>(2000000, 10000000, 42));
        write(writer.offer<3>(11000000, 12000000, 43));
        write(writer.offer<3>(12000000, 12000000, 44));
        writer.close();
    }
    return std::cout ? 0 : 2;
}
