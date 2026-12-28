// SPDX-License-Identifier: MIT
// Ordinary in-process Runtime only. Publish once, drain two reject queues.
#include <rove/runtime.hpp>
#include <chrono>
#include <iomanip>
#include <iostream>
#ifdef _WIN32
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#include <time.h>
#endif

namespace {
using namespace rove;
using Clock = std::chrono::steady_clock;
constexpr unsigned warmup = 10000, count = 200000;

void check(bool ok) {
    if (!ok) throw std::runtime_error("ordinary delivery invariant");
}
std::uint64_t process_ns() {
#ifdef _WIN32
    FILETIME born{}, end{}, kernel{}, user{};
    check(GetProcessTimes(GetCurrentProcess(), &born, &end, &kernel, &user) != 0);
    auto ticks = [](FILETIME t) {
        return (std::uint64_t(t.dwHighDateTime) << 32) + t.dwLowDateTime;
    };
    return 100 * (ticks(kernel) + ticks(user));
#else
    timespec t{};
    check(clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t) == 0);
    return std::uint64_t(t.tv_sec) * 1000000000 + t.tv_nsec;
#endif
}
std::uint64_t peak_bytes() {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS p{};
    check(GetProcessMemoryInfo(GetCurrentProcess(), &p, sizeof p) != 0);
    return p.PeakWorkingSetSize;
#else
    rusage r{};
    check(getrusage(RUSAGE_SELF, &r) == 0);
    return std::uint64_t(r.ru_maxrss) * 1024;
#endif
}
void verify(const Sample& sample, const Temperature& value) {
    check(sample && sample->sequence == value.sequence && sample->stamp_ns == value.stamp_ns &&
          sample->celsius == value.celsius && sample->variance == value.variance);
}
void run() {
    Runtime graph;
    auto writer = graph.add_node("/source");
    auto first = graph.add_node("/first"), second = graph.add_node("/second");
    auto topic = graph.advertise(writer, "/temperature");
    auto a = graph.subscribe(first, "/temperature", 1, Overflow::reject);
    auto b = graph.subscribe(second, "/temperature", 1, Overflow::reject);
    for (auto node : {writer, first, second}) graph.transition(node, State::active);

    std::vector<std::uint64_t> ns(count);
    auto cycle = [&](std::uint64_t i) {
        Temperature v{i, i * 1000000, 18 + (i % 97) / 16.0, (i % 7) / 1024.0};
        auto start = Clock::now();
        auto status = graph.publish(topic, v);
        auto x = graph.take(a);
        auto y = graph.take(b);
        auto finish = Clock::now();
        check(status == Result::accepted);
        verify(x, v);
        verify(y, v);
        return std::chrono::duration_cast<std::chrono::nanoseconds>(finish - start).count();
    };
    for (unsigned i = 1; i <= warmup; ++i) cycle(i);
    auto cpu = process_ns();
    auto begin = Clock::now();
    for (unsigned i = 0; i < count; ++i) ns[i] = cycle(warmup + i + 1);
    auto wall = std::chrono::duration<double>(Clock::now() - begin).count();
    cpu = process_ns() - cpu;
    check(wall > 0);
    const auto& state = graph.topic(topic);
    check(state.accepted == count + warmup && !state.gaps && !state.rejected);
    std::uint64_t dropped = 0;
    for (auto id : {a, b}) {
        const auto& q = graph.inbox(id);
        const auto& m = q.metrics();
        check(!q.queued() && m.enqueued == count + warmup && m.delivered == m.enqueued &&
              m.high_water == 1 && !m.rejected);
        dropped += m.dropped;
    }
    check(!dropped);
    std::sort(ns.begin(), ns.end());
    std::cout << std::setprecision(15)
              << "{\"warmup\":" << warmup << ",\"publications\":" << count
              << ",\"verified_deliveries\":" << 2 * count << ",\"dropped\":" << dropped
              << ",\"rejected\":" << state.rejected << ",\"sequence_gaps\":" << state.gaps
              << ",\"p50_ns\":" << ns[count / 2 - 1] << ",\"p95_ns\":" << ns[count * 95 / 100 - 1]
              << ",\"p99_ns\":" << ns[count * 99 / 100 - 1]
              << ",\"zero_ns\":" << std::count(ns.begin(), ns.end(), 0)
              << ",\"wall_s\":" << wall << ",\"cpu_ns\":" << cpu
              << ",\"peak_bytes\":" << peak_bytes() << ",\"publications_s\":" << count / wall
              << ",\"deliveries_s\":" << 2 * count / wall << "}\n";
}
}
int main() {
    try { run(); }
    catch (const std::exception&) { return 1; }
}
