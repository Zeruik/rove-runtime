// SPDX-License-Identifier: MIT
#pragma once
#include "runtime.hpp"
#include <array>
#include <cstring>
#include <istream>
#include <ostream>

namespace rove::wire {
static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559,
              "RVF requires IEEE binary64");
using Byte = unsigned char;
using Frame = std::array<Byte, 48>;
using Header = std::array<Byte, 16>;
enum class Kind : Byte { temperature = 1, ack = 2, health = 3, ok = 4 };
struct Message { Kind kind; Temperature sample; };

inline void put(Byte* out, std::uint64_t x, unsigned width) noexcept {
    for (unsigned i = 0; i < width; ++i) {
        out[i] = static_cast<Byte>(x & 255);
        x >>= 8;
    }
}
inline std::uint64_t get(const Byte* data, unsigned width) noexcept {
    std::uint64_t x = 0;
    while (width) x = (x << 8) | data[--width];
    return x;
}
inline void put_real(Byte* data, double value) noexcept {
    std::uint64_t raw;
    std::memcpy(&raw, &value, 8);
    put(data, raw, 8);
}
inline double get_real(const Byte* data) noexcept {
    const auto raw = get(data, 8);
    double x;
    std::memcpy(&x, &raw, 8);
    return x;
}

inline constexpr auto crc_table() noexcept {
    std::array<std::uint32_t, 256> table{};
    for (std::uint32_t i = 0; i < table.size(); ++i) {
        auto c = i;
        for (unsigned j = 0; j < 8; ++j) c = (c >> 1) ^ ((c & 1) ? 0xedb88320u : 0u);
        table[i] = c;
    }
    return table;
}
inline std::uint32_t crc(const Byte* bytes, std::size_t length) noexcept {
    static constexpr auto table = crc_table();
    std::uint32_t c = 0xffffffffu;
    for (std::size_t i = 0; i < length; ++i) c = (c >> 8) ^ table[(c ^ bytes[i]) & 255u];
    return ~c;
}
inline void validate(Kind kind, const Temperature& s) {
    if (kind < Kind::temperature || kind > Kind::ok) throw std::invalid_argument("kind");
    if (!s.valid()) throw std::invalid_argument("sample_range");
    if ((kind == Kind::health || kind == Kind::ok) &&
        (s.stamp_ns || s.celsius != 0 || s.variance != 0 ||
         std::signbit(s.celsius) || std::signbit(s.variance)))
        throw std::invalid_argument("health_payload");
}
inline Frame encode(Kind kind, const Temperature& sample) {
    validate(kind, sample);
    Frame frame{'R','O','V','E',1,0,static_cast<Byte>(kind),0,48};
    auto* p = frame.data();
    put(p+12, sample.sequence, 8);
    put(p+20, sample.stamp_ns, 8);
    put_real(p+28, sample.celsius);
    put_real(p+36, sample.variance);
    put(p+44, crc(p, 44), 4);
    return frame;
}
inline Message decode(const Frame& frame) {
    const auto* p = frame.data();
    if (std::memcmp(p, "ROVE", 4) != 0) throw std::invalid_argument("wire_magic");
    if (p[4] != 1 || p[5] != 0) throw std::invalid_argument("wire_version");
    if (p[7] || get(p+8, 4) != frame.size()) throw std::invalid_argument("wire_header");
    if (crc(p, 44) != get(p+44, 4)) throw std::invalid_argument("wire_crc");
    const auto kind = static_cast<Kind>(p[6]);
    Temperature sample{get(p+12,8), get(p+20,8), get_real(p+28), get_real(p+36)};
    validate(kind, sample);
    return {kind, sample};
}
inline Header record_header(std::size_t count) {
    if (count == 0 || count > 100000) throw std::invalid_argument("record_count");
    Header h{'R','V','R','1',48};
    put(h.data()+8, count, 4);
    put(h.data()+12, crc(h.data(),12), 4);
    return h;
}
template<std::size_t N>
inline bool read_block(std::istream& in, std::array<Byte, N>& block) {
    in.read(reinterpret_cast<char*>(block.data()), N);
    if (in.gcount() == 0 && in.eof() && !in.bad()) return false;
    if (!in || in.gcount() != static_cast<std::streamsize>(N))
        throw std::runtime_error("truncated_or_failed_read");
    return true;
}
inline std::vector<Temperature> read_record(std::istream& in) {
    Header h{};
    if (!read_block(in, h)) throw std::runtime_error("empty_record");
    const auto count = get(h.data()+8, 4);
    if (h != record_header(static_cast<std::size_t>(count)))
        throw std::invalid_argument("record_header");
    std::vector<Temperature> out;
    out.reserve(static_cast<std::size_t>(count));
    Frame f{};
    for (std::uint64_t i = 1; i <= count; ++i) {
        if (!read_block(in, f)) throw std::runtime_error("short_record");
        const auto m = decode(f);
        if (m.kind != Kind::temperature || m.sample.sequence != i ||
            (!out.empty() && m.sample.stamp_ns < out.back().stamp_ns))
            throw std::invalid_argument("record_order_or_kind");
        out.push_back(m.sample);
    }
    if (in.peek() != std::char_traits<char>::eof() || !in.eof() || in.bad())
        throw std::runtime_error("record_trailing_or_io");
    return out;
}

// A transport adapter supplies exactly one full frame to transact(). A successful
// response commits after the graph reader has consumed the sample.
class Session {
    Runtime graph_;
    Id source_, reader_, route_, sub_;
    std::uint64_t last_, stamp_, retries_ = 0, delivered_ = 0;
    Frame cached_{};
    bool graph_mode_;
public:
    explicit Session(std::uint64_t last = 0, std::uint64_t stamp = 0, bool graph = true)
        : last_(last), stamp_(stamp), graph_mode_(graph) {
        if (last > max_sequence || stamp > max_time || (!last && stamp))
            throw std::invalid_argument("checkpoint");
        source_ = graph_.add_node("/lab/pipe");
        reader_ = graph_.add_node("/lab/monitor");
        route_ = graph_.advertise(source_, "/lab/temperature");
        sub_ = graph_.subscribe(reader_, "/lab/temperature", 1, Overflow::reject);
        graph_.transition(source_, State::active);
        graph_.transition(reader_, State::active);
    }
    Frame transact(const Frame& f) {
        const auto m = decode(f);
        const auto& s = m.sample;
        if (m.kind == Kind::health) {
            if (!graph_.health("/lab/monitor", s.sequence).success)
                throw std::runtime_error("unavailable");
            return encode(Kind::ok, s);
        }
        if (m.kind != Kind::temperature) throw std::invalid_argument("direction");
        if (delivered_ && cached_ == f) {
            ++retries_;
            return encode(Kind::ack, s);
        }
        if (s.sequence != last_ + 1 || s.stamp_ns < stamp_)
            throw std::invalid_argument("wire_order");
        if (graph_mode_) {
            if (graph_.publish(route_, s) != Result::accepted)
                throw std::runtime_error("delivery_failed");
            const auto delivery = graph_.next();
            if (!delivery.sample || delivery.reader != sub_ ||
                delivery.sample->sequence != s.sequence)
                throw std::runtime_error("dispatch_failed");
        }
        cached_ = f;
        last_ = s.sequence;
        stamp_ = s.stamp_ns;
        ++delivered_;
        return encode(Kind::ack, s);
    }
    std::uint64_t last() const noexcept { return last_; }
    std::uint64_t delivered() const noexcept { return delivered_; }
    std::uint64_t retries() const noexcept { return retries_; }
};
} // namespace rove::wire
