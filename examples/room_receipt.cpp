// SPDX-License-Identifier: MIT
// Finite RSL1 trace verifier. No file, process, device or network API.
#include <rove/room_lifecycle.hpp>
#include <iostream>
#include <sstream>
using namespace rove::room::v1;

static std::string line() {
    char buf[192]{};
    if (!std::cin.getline(buf,sizeof buf) || std::cin.eof()) throw std::invalid_argument("line");
    std::string s(buf, static_cast<std::size_t>(std::cin.gcount()-1));
    if (!s.empty() && s.back()=='\r') s.pop_back();
    return s;
}

int main() try {
    std::string header=line(), magic, session;
    unsigned mode;
    std::istringstream intro(header);
    if (!(intro>>magic>>session>>mode) || mode>1 ||
        header!="RSL1 "+session+" "+std::to_string(mode)) return 2;
    Reader temp(session,1,mode), humidity(session,2,mode);
    for (unsigned i=0; i<64; ++i) {
        const auto row=line();
        if (row=="END 5c1b1d10530eba14e2b1d10729cdd8e458f42379bf6a2080b3a2fc847fcda7aa") {
            if (!temp.terminal() || !humidity.terminal() || std::cin.peek()!=EOF) return 3;
            std::cout<<"RSL1 consistent receipts="<<mode<<" unknownTickets="
                     <<temp.unknown()+humidity.unknown()<<"\n";
            return 0;
        }
        Ticket t{};
        std::string tag;
        std::istringstream fields(row);
        if (!(fields>>t.session>>t.kind>>t.generation>>tag>>t.sequence) ||
            t.session!=session || (t.kind!=1 && t.kind!=2) || !t.generation ||
            row!=session+" "+std::to_string(t.kind)+" "+std::to_string(t.generation)+
                 " "+tag+" "+std::to_string(t.sequence)) return 4;
        auto& reader=t.kind==1 ? temp : humidity;
        if (tag=="confirmed" || tag=="duplicate" || tag=="stale" || tag=="inactive") {
            if (!mode || reader.confirm(t)!=tag) return 5;
        } else if (!reader.consume(t,tag)) return 6;
    }
    return 7;
} catch (const std::exception&) { return 8; }
