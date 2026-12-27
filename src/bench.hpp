// SPDX-License-Identifier: MIT
#pragma once
#include "platform.hpp"
#include <chrono>
#include <csignal>
#include <iomanip>
#include <iostream>
#include <numeric>

namespace rove {
using Steady = std::chrono::steady_clock;
inline void benchmark(std::size_t n, std::size_t warm, bool with_wire,
                      volatile std::sig_atomic_t& stopped) {
    Runtime runtime;
    const auto producer = runtime.add_node("/bench/source");
    const auto consumer = runtime.add_node("/bench/sink");
    const auto path = runtime.advertise(producer, "/bench/temperature");
    const auto reader = runtime.subscribe(consumer, "/bench/temperature", 1, Overflow::reject);
    runtime.transition(producer, State::active);
    runtime.transition(consumer, State::active);

    std::vector<std::uint64_t> elapsed(n);
    auto round = [&](std::size_t i) {
        Temperature x{std::uint64_t(i), std::uint64_t(i)*1000000,
                      20.0 + double(i % 64) / 16.0, 0.04};
        const auto start = Steady::now();
        if (with_wire) x = wire::decode(wire::encode(wire::Kind::temperature, x)).sample;
        if (runtime.publish(path, x) != Result::accepted)
            throw std::runtime_error("bench_publish");
        const auto y = runtime.take(reader);
        const auto end = Steady::now();
        if (!y || y->sequence != i || y->stamp_ns != std::uint64_t(i)*1000000 ||
            y->celsius != 20.0 + double(i % 64)/16.0 || y->variance != 0.04)
            throw std::runtime_error("bench_mismatch");
        return std::chrono::duration_cast<std::chrono::nanoseconds>(end - start).count();
    };
    for (std::size_t i = 0; i < warm; ++i) {
        if (stopped) return;
        round(i+1);
    }
    const auto before = platform::cpu_seconds();
    const auto begin = Steady::now();
    for (std::size_t i = 0; i < n; ++i) {
        if (stopped) return;
        elapsed[i] = static_cast<std::uint64_t>(round(warm+i+1));
    }
    const auto wall = std::chrono::duration<double>(Steady::now()-begin).count();
    const auto cpu = platform::cpu_seconds()-before;
    const auto peak = platform::peak_bytes();
    if (wall <= 0.0) throw std::runtime_error("bench_clock");
    std::sort(elapsed.begin(), elapsed.end());
    const auto percentile = [&](std::size_t p) { return elapsed[(n*p+99)/100-1]; };
    const auto& m = runtime.inbox(reader).metrics();
    std::cout << std::setprecision(12) << "{\"mode\":\"" << (with_wire ? "local_rvf" : "local")
              << "\",\"count\":" << n << ",\"warmup\":" << warm
              << ",\"delivered\":" << m.delivered-warm << ",\"dropped\":" << m.dropped
              << ",\"rejected\":" << m.rejected << ",\"p50_ns\":" << percentile(50)
              << ",\"p95_ns\":" << percentile(95) << ",\"p99_ns\":" << percentile(99)
              << ",\"wall_s\":" << wall << ",\"cpu_s\":" << cpu
              << ",\"cpu_one_core_pct\":" << cpu*100.0/wall
              << ",\"peak_bytes\":" << peak << ",\"per_second\":" << double(n)/wall << "}\n";
}
} // namespace rove
