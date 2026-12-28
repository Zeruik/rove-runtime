// SPDX-License-Identifier: MIT
// Synthetic world-aligned sensor only. No rotation or gravity in this fixture.
#include <rove/imu.hpp>
#include <iostream>

#include <sstream>
#include <string_view>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

namespace {
// Fixed teaching profile, deliberately narrower than a general JSON decoder.
// Keep the two available axes and both clocks, without inventing 3D fields.
struct Planar {
    std::uint64_t sequence{}, stamp_ns{}, received_ns{};
    double ax{}, ay{};
    bool valid() const noexcept {
        return sequence >= 1 && sequence <= 9 && stamp_ns == (sequence-1)*12500000 &&
               received_ns == stamp_ns+1000000 && ax == sequence/8.0 &&
               ay == -static_cast<double>(sequence)/16;
    }
};

constexpr auto prefix = R"({"clock":"local","device":"lesson.imu","drift_ppm":0,"flags":[],"frame":"world_xy","n":)";
constexpr auto arrival = R"(,"origin_ns":0,"received_ns":)";
constexpr auto capture = R"(,"seq":"A","source_ns":)";
constexpr auto corrected = R"(,"stream":"imu","t_ns":)";
constexpr auto axes = R"(,"units":{"ax":"m/s^2","ay":"m/s^2"},"values":{"ax":)";
constexpr auto ykey = R"(,"ay":)";

std::string serialize(const Planar& v) {
    std::ostringstream out;
    out << prefix << v.sequence-1 << arrival << v.received_ns << capture << v.stamp_ns
        << corrected << v.stamp_ns << axes << v.ax << ykey << v.ay << "}}";
    return out.str();
}

bool literal(std::istream& input, std::string_view token) {
    for (char c : token) if (input.get() != c) return false;
    return true;
}

int reject(const char* reason) {
    std::cerr << reason << '\n';
    return 2;
}

int replay() {
    using namespace rove;
#ifdef _WIN32
    // Text mode hides trailing bytes after Ctrl-Z and rewrites LF.
    if (_setmode(_fileno(stdin), _O_BINARY) == -1 ||
        _setmode(_fileno(stdout), _O_BINARY) == -1) return reject("binary_mode");
#endif
    std::array<Planar,9> rows{};
    std::uint64_t expected = 0;
    for (auto& v : rows) {
        char buffer[513]{};
        if (!std::cin.getline(buffer, sizeof buffer) || std::cin.eof()) return reject("row_size_or_count");
        std::string line(buffer, static_cast<std::size_t>(std::cin.gcount()-1));
        if (!line.empty() && line.back() == '\r') line.pop_back();
        std::istringstream in(line);
        std::uint64_t n{}, tick{};
        if (!literal(in,prefix) || !(in >> n)) return reject("profile_or_clock");
        if (n != expected++) return reject("sequence");
        v.sequence = n+1;
        if (!literal(in,arrival) || !(in >> v.received_ns) || !literal(in,capture) ||
            !(in >> v.stamp_ns) || !literal(in,corrected) || !(in >> tick))
            return reject("clock_fields");
        if (tick != v.stamp_ns || tick != n*12500000 || v.received_ns != tick+1000000)
            return reject("clock_skew");
        if (!literal(in,axes) || !(in >> v.ax) || !literal(in,ykey) || !(in >> v.ay) ||
            !v.valid() || serialize(v) != line) return reject("values_or_encoding");
    }
    if (std::cin.peek() != std::char_traits<char>::eof() || std::cin.bad() || !std::cin.eof())
        return reject("trailing_input");

    TypedRuntime<Planar> graph;
    const auto source = graph.add_node("/lesson/replay");
    const auto sink = graph.add_node("/lesson/check");
    const auto topic = graph.advertise(source, "/lesson/planar");
    const auto reader = graph.subscribe(sink, "/lesson/planar", 1, Overflow::reject);
    graph.transition(source, State::active);
    graph.transition(sink, State::active);
    std::ostringstream delivered;
    for (const auto& v : rows) {
        if (graph.publish(topic,v) != Result::accepted) return reject("publish");
        auto x = graph.take(reader);
        if (!x) return reject("delivery");
        delivered << serialize(*x) << '\n';
    }
    std::cout << delivered.str();
    return std::cout.flush() ? 0 : 1;
}
} // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::string_view(argv[1]) == "--replay") return replay();
    if (argc != 1) return reject("usage: imu_csv [--replay]");
    using namespace rove;
    ImuRuntime graph;
    const auto source = graph.add_node("/lesson/source");
    const auto sink = graph.add_node("/lesson/export");
    const auto topic = graph.advertise(source, "/lesson/imu");
    const auto reader = graph.subscribe(sink, "/lesson/imu", 1, Overflow::reject);
    graph.transition(source, State::active);
    graph.transition(sink, State::active);
    std::cout << "schema,source,stream,device,clock,origin_ns,drift_ppm,frame,seq,n,"
                 "source_ns,received_ns,flags,x,y,vx,vy,ax,ay,cx,cy,battery,gray8\n";
    for (unsigned i = 1; i <= 9; ++i) {
        Imu v;
        v.sequence = i;
        v.stamp_ns = (i-1)*12500000ULL;
        v.frame_id = "lesson_imu";
        v.frame = ImuFrame::right_handed_flu_enu;
        v.angular_unit = AngularRateUnit::radians_per_second;
        v.acceleration_unit = AccelerationUnit::metres_per_second_squared;
        v.orientation_xyzw = {0,0,0,1};
        v.linear_acceleration = {i/8.0, -double(i)/16, 0};
        if (graph.publish(topic, v) != Result::accepted) return 1;
        const auto x = graph.take(reader);
        if (!x) return 1;
        std::cout << "kinet.recording/1,synthetic,imu,lesson.imu,local,0,0,world_xy,A,"
                  << (x->sequence-1) << ',' << x->stamp_ns << ',' << x->stamp_ns+1000000
                  << ",,,,,," << x->linear_acceleration[0] << ','
                  << x->linear_acceleration[1] << ",,,,\n";
    }
    return std::cout.flush() ? 0 : 1;
}
