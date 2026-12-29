// SPDX-License-Identifier: MIT
#pragma once
#include <chrono>
#include <thread>
#include <cerrno>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#elif defined(__linux__)
#include <time.h>
#endif

namespace rove::platform {
// Single owner. The deadline and all post-wait checks use steady_clock.
// Never adjust timer resolution or process/thread priority.
class LocalWait final {
    using Clock=std::chrono::steady_clock;
    bool native_{};
    bool fallback_{};
#ifdef _WIN32
    HANDLE timer_{};
#endif
    bool once(long long ns) noexcept {
#ifdef _WIN32
        LARGE_INTEGER due{};
        due.QuadPart=-(ns/100+(ns%100!=0)); // relative, never round down
        if (!SetWaitableTimer(timer_,&due,0,nullptr,nullptr,FALSE)) return false;
        return WaitForSingleObject(timer_,INFINITE)==WAIT_OBJECT_0;
#elif defined(__linux__)
        timespec remaining{static_cast<time_t>(ns/1000000000),static_cast<long>(ns%1000000000)};
        const int err=clock_nanosleep(CLOCK_MONOTONIC,0,&remaining,nullptr);
        return err==0 || err==EINTR;
#else
        (void)ns;
        return false;
#endif
    }
public:
    explicit LocalWait(bool enable=false,bool simulate_unavailable=false) noexcept {
        if (!enable) return;
        if (!simulate_unavailable) {
#ifdef _WIN32
            constexpr DWORD high_resolution=0x00000002;
            timer_=CreateWaitableTimerExW(nullptr,nullptr,high_resolution,
                                          TIMER_MODIFY_STATE|SYNCHRONIZE);
            native_=timer_!=nullptr;
#elif defined(__linux__)
            native_=true;
#endif
        }
        fallback_=!native_;
    }
    LocalWait(const LocalWait&)=delete;
    LocalWait& operator=(const LocalWait&)=delete;
    ~LocalWait() {
#ifdef _WIN32
        if (timer_) CloseHandle(timer_);
#endif
    }
    const char* backend() const noexcept {
        if (!native_) return fallback_?"fallback":"standard";
#ifdef _WIN32
        return "waitable-high";
#else
        return "clock-monotonic";
#endif
    }
    void until(Clock::time_point target) {
        for (;;) {
            const auto current=Clock::now();
            if (current>=target) return;
            if (!native_) {
                std::this_thread::sleep_until(target);
                continue;
            }
            const auto ns=std::chrono::ceil<std::chrono::nanoseconds>(target-current).count();
            if (!once(ns)) {
                native_=false;
                fallback_=true;
            }
        }
    }
};
} // namespace rove::platform
