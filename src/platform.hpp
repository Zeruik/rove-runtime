// SPDX-License-Identifier: MIT
#pragma once
#include <rove/wire.hpp>
#include "paths.hpp"
#include <cstdio>
#include <cerrno>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <psapi.h>
#include <io.h>
#ifdef _MSC_VER
#include <share.h>
#endif
#include <fcntl.h>
#include <sys/stat.h>
#else
#include <sys/resource.h>
#include <fcntl.h>
#include <unistd.h>
#endif

namespace rove::platform {
inline void binary_pipes() {
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) == -1 || _setmode(_fileno(stdout), _O_BINARY) == -1)
        throw std::runtime_error("pipe_mode");
#endif
}
inline double cpu_seconds() {
#ifdef _WIN32
    FILETIME birth{}, end{}, kernel{}, user{};
    if (!GetProcessTimes(GetCurrentProcess(), &birth, &end, &kernel, &user))
        throw std::runtime_error("cpu_measurement");
    const auto ticks = [](const FILETIME& t) {
        return (std::uint64_t(t.dwHighDateTime) << 32) + t.dwLowDateTime;
    };
    return double(ticks(kernel) + ticks(user)) / 1.0e7;
#else
    rusage ru{};
    if (getrusage(RUSAGE_SELF, &ru)) throw std::runtime_error("cpu_measurement");
    return double(ru.ru_utime.tv_sec + ru.ru_stime.tv_sec) +
           double(ru.ru_utime.tv_usec + ru.ru_stime.tv_usec) / 1.0e6;
#endif
}
inline std::uint64_t peak_bytes() {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS counts{};
    if (!GetProcessMemoryInfo(GetCurrentProcess(), &counts, sizeof counts))
        throw std::runtime_error("memory_measurement");
    return counts.PeakWorkingSetSize;
#elif defined(__linux__)
    // VmHWM tracks this program image. ru_maxrss may retain the high-water
    // mark of a larger launcher across exec on Linux.
    std::ifstream status("/proc/self/status");
    std::string label;
    while (status >> label) {
        if (label == "VmHWM:") {
            std::uint64_t kib = 0;
            std::string unit;
            if (status >> kib >> unit && unit == "kB" && kib) return kib * 1024;
            break;
        }
        status.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
    }
    throw std::runtime_error("memory_measurement");
#else
    rusage ru{};
    if (getrusage(RUSAGE_SELF, &ru)) throw std::runtime_error("memory_measurement");
#ifdef __APPLE__
    return static_cast<std::uint64_t>(ru.ru_maxrss);
#else
    return static_cast<std::uint64_t>(ru.ru_maxrss) * 1024;
#endif
#endif
}

inline void write_record(const std::string& path, const std::vector<Temperature>& data) {
    require_local_path(path);
    const auto header = wire::record_header(data.size());
    if (std::filesystem::u8path(path).extension() != ".rvr")
        throw std::invalid_argument("expected_rvr_extension");
    // Exclusive creation also rejects existing symlinks. A failed write leaves
    // an invalid, detectable partial file for the caller to inspect.
#ifdef _WIN32
    const auto name = std::filesystem::u8path(path).wstring();
#ifdef _MSC_VER
    int fd = -1;
    if (_wsopen_s(&fd, name.c_str(), _O_CREAT | _O_EXCL | _O_WRONLY | _O_BINARY | _O_NOINHERIT,
                  _SH_DENYRW, _S_IREAD | _S_IWRITE)) fd = -1;
#else
    const int fd = _wopen(name.c_str(), _O_CREAT | _O_EXCL | _O_WRONLY | _O_BINARY | _O_NOINHERIT,
                         _S_IREAD | _S_IWRITE);
#endif
#else
    const int fd = ::open(path.c_str(), O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
#endif
    if (fd < 0) throw std::runtime_error("record_exists_or_inaccessible");
    auto close_fd = [fd] {
#ifdef _WIN32
        return _close(fd);
#else
        return ::close(fd);
#endif
    };
    auto write_block = [fd](const auto& block) {
        std::size_t pos = 0;
        while (pos < block.size()) {
#ifdef _WIN32
            const auto n = _write(fd, block.data()+pos, static_cast<unsigned>(block.size()-pos));
#else
            const auto n = ::write(fd, block.data()+pos, block.size()-pos);
#endif
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) throw std::runtime_error("record_write");
            pos += static_cast<std::size_t>(n);
        }
    };
    try {
        write_block(header);
        for (const auto& s : data) write_block(wire::encode(wire::Kind::temperature, s));
    } catch (...) {
        close_fd();
        throw;
    }
    if (close_fd()) throw std::runtime_error("record_close");
}
} // namespace rove::platform
