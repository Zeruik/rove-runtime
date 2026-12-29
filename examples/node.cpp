// SPDX-License-Identifier: MIT
#include "../src/platform.hpp"
#include <iostream>
#include <sstream>
#ifdef _WIN32
#include <fcntl.h>
#endif

namespace {
using U = std::uint64_t;
struct Session {
    std::uint32_t crc = 0xffffffffu;
    void emit(const std::string& line) {
        static constexpr auto table = rove::wire::crc_table();
        for (unsigned char c : line) crc = (crc >> 8) ^ table[(crc ^ c) & 255u];
        std::cout << line << std::flush;
        if (!std::cout) throw std::runtime_error("reader closed");
    }
};
template<unsigned Kind> struct Field {
    U sequence, stamp_ns;
    int value;
    bool valid() const noexcept {
        return sequence && stamp_ns <= rove::max_time &&
            (Kind == 1 ? value >= -273150 && value <= 100000 :
             Kind == 2 ? value >= 0 && value <= 100000 : value >= 0);
    }
};

template<unsigned Kind> class Source {
    using T = Field<Kind>;
    rove::TypedRuntime<T> bus;
    rove::Id topic, reader;
    U seq = 0;
public:
    explicit Source(const char* name) {
        auto src = bus.add_node("/lab/source"), dst = bus.add_node("/lab/node");
        topic = bus.advertise(src, name);
        reader = bus.subscribe(dst, name, 1, rove::Overflow::reject);
        bus.transition(src, rove::State::active);
        bus.transition(dst, rove::State::active);
    }
    void send(Session& session, U tick, int value) {
        if (bus.publish(topic, T{++seq,tick*10000000,value}) != rove::Result::accepted)
            throw std::runtime_error("publish rejected");
        auto sample = bus.take(reader);
        if (!sample) throw std::runtime_error("missing delivery");
        auto visible = sample->stamp_ns + ((tick==20 || tick==40) ? 9000000 : 1000000);
        std::ostringstream row;
        row << "RN1 lab " << Kind << ' ' << sample->sequence << ' '
                  << sample->stamp_ns << ' ' << visible << ' ' << sample->value << '\n';
        session.emit(row.str());
    }
};
}

int main(int argc, char** argv) {
    const bool seal = argc == 2 && std::string(argv[1]) == "--sealed";
    if (argc != 1 && !seal) return 2;
    Session session;
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) == -1) return 2;
#endif
    Source<1> temp("/lab/temp");
    Source<2> humidity("/lab/humidity");
    Source<3> marker("/lab/batch");
    if (seal) std::cout << "RN1-BEGIN lab 60 30 6\n" << std::flush;
    for (int i=0; i<60; ++i) {
        temp.send(session, i, 20000 + 10*i + (i>=30 ? 2000 : 0));
        if (i%2==0) humidity.send(session, i, 40000 + 100*(i%8));
        if (i%10==0) marker.send(session, i, i/10);
    }
    if (seal) std::cout << "RN1-END lab " << ~session.crc << '\n' << std::flush;
    if (!std::cout) return 3;
    std::cerr << rove::platform::cpu_seconds() << ' ' << rove::platform::peak_bytes() << '\n';
}
