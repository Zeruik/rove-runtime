// SPDX-License-Identifier: MIT
#include <rove/pull.hpp>
#include <rove/room.hpp>
#include <charconv>
#include <iostream>
#include <sstream>
#include <string_view>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

namespace {
using namespace rove;
using namespace rove::room;
U number(std::string_view token) {
    U n{};
    auto end=token.data()+token.size();
    auto r=std::from_chars(token.data(),end,n);
    if (r.ec!=std::errc{} || r.ptr!=end) throw std::invalid_argument("number");
    return n;
}

template<class Block>
void send(const Block& b) {
    std::cout.write(reinterpret_cast<const char*>(b.data()),b.size());
    if (!std::cout) throw std::runtime_error("pipe");
}
}

int main(int argc,char** argv) try {
#ifdef _WIN32
    if (_setmode(_fileno(stdin),_O_BINARY)<0 || _setmode(_fileno(stdout),_O_BINARY)<0) return 2;
#endif
    std::vector<Temperature> rows;
    for (U i=1;i<=20;++i)
        rows.push_back({i,i*step,i<=7?20+0.125*double(i):23,0.04});
    if (argc==4 && std::string_view(argv[1])=="snapshot") {
        // One bounded RVR1 prefix, followed by ordinary RQP1 credits.
        wire::Header h{};
        if (!wire::read_block(std::cin,h)) return 2;
        auto count=static_cast<std::size_t>(wire::get(h.data()+8,4));
        if (h!=wire::record_header(count)) return 2;
        std::string bytes(reinterpret_cast<const char*>(h.data()),h.size());
        bytes.resize(h.size()+48*count);
        if (!std::cin.read(bytes.data()+h.size(),static_cast<std::streamsize>(48*count))) return 2;
        std::istringstream input(bytes);
        rows=wire::read_record(input);
        // The owner compares the complete echo before issuing any credit.
        std::cout.write("RSX1",4).write(bytes.data(),static_cast<std::streamsize>(bytes.size()));
        if (!std::cout.flush()) return 2;
        auto after=number(argv[3]);
        if (after>=rows.size()) return 2;
        pull::v1::serve(std::cin,std::cout,rows,number(argv[2]),static_cast<std::size_t>(after));
    } else if (argc==4 && std::string_view(argv[1])=="pull") {
        auto after=number(argv[3]);
        if (after>=rows.size()) return 2;
        pull::v1::serve(std::cin,std::cout,rows,number(argv[2]),static_cast<std::size_t>(after));
    } else if (argc==2 && std::string_view(argv[1])=="archive") {
        send(wire::record_header(rows.size()));
        for (const auto& x: rows) send(wire::encode(wire::Kind::temperature,x));
    } else if (argc==3) {
        std::string_view mode(argv[1]), policy(argv[2]);
        if ((mode!="events" && mode!="copies") ||
            (policy!="hold" && policy!="velocity" && policy!="gap")) return 2;
        room::Session route(cap,policy!="hold");
        for (const auto& x: rows) {
            auto i=x.sequence, t=x.stamp_ns, now=t+8*ms;
            auto d=(i==5 || (i==3 && policy=="gap")) ? route.disconnect(now) :
                route.observe({0,i,t,t+3*ms,now,x.celsius});
            if (mode=="copies" && d.send) send(wire::encode(wire::Kind::temperature,x));
            if (i==19) { route.cancel(); break; }
        }
        if (!route.complete()) return 2;
        if (mode=="events")
            for (std::size_t i=0;i<route.bytes()/72;++i) send(route.frame(i));
    } else return 2;
    return std::cout.flush()?0:2;
} catch (const std::exception&) { return 2; }
