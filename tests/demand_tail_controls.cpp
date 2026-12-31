// SPDX-License-Identifier: MIT
// Disjoint diagnostics for the frozen full-pair trace. No runtime linkage.
#if defined(ROVE_TAIL_PAD)
// Never called. Link this object ahead of the trial code to displace .text.
// The driver measures the actual displacement and rejects a different build.
#define PAD(n) extern "C" [[gnu::noinline,gnu::used,gnu::aligned(16)]] void rove_pad_##n() {}
extern "C" [[gnu::noinline,gnu::used,gnu::aligned(64)]] void rove_pad_1() {}
#if ROVE_TAIL_PAD >= 32
PAD(2)
#endif
#if ROVE_TAIL_PAD >= 48
PAD(3)
#endif
#elif defined(ROVE_TAIL_NULL)
#include <chrono>
// Separate translation unit, no LTO. The outer wall and CPU clocks stay real.
extern "C" std::chrono::steady_clock::time_point rove_empty_clock() noexcept {
    return {};
}
#else
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <ctime>
#include <iostream>
#include <vector>

int main() {
    using Clock=std::chrono::steady_clock;
    static_assert(Clock::is_steady);
    timespec resolution{};
    if (::clock_getres(CLOCK_MONOTONIC,&resolution)!=0) return 2;
    constexpr unsigned count=65536*8;
    std::vector<std::int64_t> ns(count);
    auto pair=[] {
        auto start=Clock::now();
        return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
    };
    for (unsigned i=0;i<128*8;++i) if (pair()<0) return 3;
    for (unsigned round=1;round<=4;++round) {
        for (auto& item:ns) item=pair();
        std::sort(ns.begin(),ns.end());
        auto rank=[&](unsigned pct) { return ns[(pct*count+99)/100-1]; };
        auto first=std::upper_bound(ns.begin(),ns.end(),0);
        if (ns.front()<0 || first==ns.end()) return 4;
        std::cout<<"{\"round\":"<<round<<",\"pairs\":"<<count
                 <<",\"nominal_ns\":"<<resolution.tv_sec*1000000000LL+resolution.tv_nsec
                 <<",\"zero\":"<<first-ns.begin()<<",\"min_positive_ns\":"<<*first
                 <<",\"p50_ns\":"<<rank(50)<<",\"p95_ns\":"<<rank(95)
                 <<",\"p99_ns\":"<<rank(99)<<",\"max_ns\":"<<ns.back()<<"}\n";
    }
}
#endif
