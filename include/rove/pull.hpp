// SPDX-License-Identifier: MIT
#pragma once
#include <rove/wire.hpp>

// RQP1 v1.0. Trusted, single-reader, immutable temperature history.
namespace rove::pull::v1 {
using Credit = std::array<wire::Byte,24>;

inline Credit credit(std::uint64_t generation, std::uint32_t sequence) {
    Credit c{'R','Q','P','1',0,1,0,0};
    wire::put(c.data()+8, generation, 8);
    wire::put(c.data()+16, sequence, 4);
    wire::put(c.data()+20, wire::crc(c.data(),20), 4);
    return c;
}

// The owner supplies a verified snapshot and the authorized checkpoint.
// No ahead-of-demand emission. EOF cancels this process's grant.
inline void serve(std::istream& input, std::ostream& output,
                  const std::vector<Temperature>& snapshot,
                  std::uint64_t generation, std::size_t after) {
    if (!generation || snapshot.empty() || snapshot.size()>100000 || after>=snapshot.size())
        throw std::invalid_argument("pull_grant");
    Credit request{};
    while (wire::read_block(input,request)) {
        if (after>=snapshot.size() || request!=credit(generation,static_cast<std::uint32_t>(after+1)))
            throw std::invalid_argument("pull_request");
        const auto& sample=snapshot[after];
        if (sample.sequence!=after+1 || (after && sample.stamp_ns<snapshot[after-1].stamp_ns))
            throw std::invalid_argument("pull_snapshot");
        const auto frame=wire::encode(wire::Kind::temperature,sample);
        output.write(reinterpret_cast<const char*>(request.data()),request.size());
        output.write(reinterpret_cast<const char*>(frame.data()),frame.size());
        output.flush();
        if (!output) throw std::runtime_error("pull_output");
        ++after;
    }
}
} // namespace rove::pull::v1
