// SPDX-License-Identifier: MIT
#include <rove/local_graph.hpp>
#include <iostream>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main(int argc,char** argv) try {
    using namespace rove;
    using namespace rove::graph::v1;
    const bool pause=argc==2 && std::string(argv[1])=="--pause";
    if (argc!=1 && !pause) return 2;
#ifdef _WIN32
    if (_setmode(_fileno(stdout),_O_BINARY)<0 || _setmode(_fileno(stdin),_O_BINARY)<0) return 2;
#endif
    Route<1> t("/lab/temp");
    Route<2> h("/lab/humidity");
    Route<3> b("/lab/batch");
    Stream stream(std::cout);
    const auto& node=t.publisher();
    stream.write("RGD1 "+node.name+" "+label(node.state)+" sim_ns 3");
    stream.write(h.descriptor(30));
    stream.write(b.descriptor(6));
    stream.write(t.descriptor(60));
    char command[24]{};
    if (!std::cin.getline(command,sizeof command)) return 2;
    if (std::string(command)=="LIST") return 0;
    if (std::string(command)!="RECORD RN1") return 2;
    unsigned revision=0;
    auto transition=[&](State state,U now) {
        t.transition(state); h.transition(state); b.transition(state);
        if (node.state!=state || h.publisher().state!=state || b.publisher().state!=state)
            throw std::logic_error("split graph");
        stream.write("STATE "+std::to_string(++revision)+" "+label(node.state)+" "+std::to_string(now));
    };
    transition(State::active,0);
    constexpr U ms=1000000;
    for (int i=0;i<60;++i) {
        const U capture=i*10*ms, visible=capture+((i==20 || i==40)?9:1)*ms;
        if (pause && i==30) {
            transition(State::paused,295*ms);
            transition(State::active,299*ms);
        }
        stream.write(t.sample(capture,visible,20000+10*i+(i>=30 ? 2000 : 0)));
        if (i%2==0) stream.write(h.sample(capture,visible,40000+100*(i%8)));
        if (i%10==0) stream.write(b.sample(capture,visible,i/10));
    }
    transition(State::closed,592*ms);
    stream.seal();
    return std::cout ? 0 : 2;
} catch (const std::exception&) { return 2; }
