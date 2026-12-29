// SPDX-License-Identifier: MIT
#pragma once
#include <rove/wire.hpp>
#include <ostream>
#include <sstream>

// RGD1 finite local recorder, one producer and at most one route per RN1 kind.
namespace rove::graph::v1 {
using U = std::uint64_t;
template<unsigned K> struct Scalar {
    static_assert(K >= 1 && K <= 3);
    U sequence, stamp_ns;
    int value;
    bool valid() const noexcept {
        return sequence && sequence <= max_sequence && stamp_ns <= max_time &&
               (K==1 ? value >= -273150 && value <= 100000 :
                K==2 ? value >= 0 && value <= 100000 : value >= 0);
    }
    static constexpr const char* schema() {
        return K==1 ? "temperature/1 mC" : K==2 ? "humidity/1 m%RH" : "batch/1 batch";
    }
};

template<unsigned K> class Route {
    TypedRuntime<Scalar<K>> graph;
    Id source, topic, sink;
    U count = 0;
public:
    explicit Route(const std::string& name) {
        source = graph.add_node("/lab/source");
        const auto reader = graph.add_node("/lab/recorder");
        topic = graph.advertise(source,name);
        sink = graph.subscribe(reader,name,1,Overflow::reject);
        graph.transition(reader,State::active);
    }
    const Node& publisher() const { return graph.node(graph.topic(topic).writer); }
    const std::string& name() const { return graph.topic(topic).name; }
    void transition(State state) { graph.transition(source,state); }
    std::string descriptor(unsigned expected) const {
        if (publisher().state!=State::configured || !expected || expected>100000)
            throw std::logic_error("descriptor");
        return "TOPIC "+name()+" "+std::to_string(K)+" "+Scalar<K>::schema()+" "+
               std::to_string(expected);
    }
    std::string sample(U capture,U visible,int value) {
        if (visible<capture || visible>max_time ||
            graph.publish(topic,{count+1,capture,value})!=Result::accepted)
            throw std::logic_error("publish");
        const auto row=graph.take(sink);
        if (!row || row->sequence!=++count) throw std::logic_error("record");
        std::ostringstream s;
        s<<"RN1 lab "<<K<<' '<<row->sequence<<' '<<row->stamp_ns<<' '<<visible<<' '<<row->value;
        return s.str();
    }
};

class Stream {
    std::ostream& out;
    std::uint32_t crc = 0xffffffffu;
public:
    explicit Stream(std::ostream& target):out(target) {}
    void write(const std::string& line) {
        static constexpr auto table=wire::crc_table();
        if (line.size()>255 || line.find_first_of("\r\n")!=std::string::npos)
            throw std::invalid_argument("row");
        const auto bytes=line+"\n";
        for (unsigned char c:bytes) crc=(crc>>8)^table[(crc^c)&255u];
        out<<bytes<<std::flush;
        if (!out) throw std::runtime_error("closed");
    }
    void seal() { out<<"END "<<~crc<<'\n'<<std::flush; }
};
} // namespace rove::graph::v1
