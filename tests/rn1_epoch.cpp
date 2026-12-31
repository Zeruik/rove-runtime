// SPDX-License-Identifier: MIT
#include <rove/rn1_epoch.hpp>
#include <iostream>
#include <stdexcept>

using namespace rove::rn1_epoch::v1;

void expect(const Reply& reply, std::string_view state, std::string_view reason) {
    if (reply.state != state || reply.reason != reason ||
        reply.frame.empty() != (state != "emitted"))
        throw std::runtime_error("epoch decision");
    std::cout << state << ' ' << reason;
    if (reply.frame.empty()) std::cout << '\n';
    else std::cout << ' ' << reply.frame;
}

int main() {
    for (auto key : {Origin{7, 11, 1}, Origin{7, 12, 2}}) {
        Source source(key);
        Origin wrong{7, key.clock + 1, key.epoch};
        expect(source.offer<3>(std::nullopt, 0, 1000000, 41), "unknown", "origin_missing");
        expect(source.offer<3>(wrong, 0, 1000000, 41), "rejected", "wrong_origin");
        expect(source.offer<3>(key, 0, 1000000, 41), "emitted", "row");
        expect(source.advance(wrong, 30000000), "rejected", "wrong_origin");
        expect(source.advance(key, std::nullopt), "unknown", "time_missing");
        expect(source.offer<3>(key, 200000, 2000000, 89), "unknown", "time_missing");
        expect(source.advance(key, 9000000), "advanced", "floor");
        expect(source.advance(key, 7000000), "rejected", "visibility_order");
        expect(source.advance(key, 9000000), "advanced", "floor");
        expect(source.offer<3>(key, 1000000, 7000000, 99), "rejected", "visibility_order");
        expect(source.offer<3>(key, 2000000, 10000000, 42), "emitted", "row");
        expect(source.offer<3>(key, 11000000, 12000000, 43), "emitted", "row");
        expect(source.offer<3>(key, 12000000, 12000000, 44), "emitted", "row");
        source.close();
        expect(source.offer<3>(key, 13000000, 13000000, 45), "rejected", "closed");
    }
    return std::cout ? 0 : 2;
}
