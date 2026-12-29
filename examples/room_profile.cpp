// SPDX-License-Identifier: MIT
// RNP1 fixed local synthetic observation profile. One request at a time.
#include <rove/room_profile.hpp>
#include <charconv>
#include <iomanip>
#include <iostream>
#include <random>
#include <sstream>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif

using rove::room::v1::Profile;

static bool number(const std::string& s, unsigned& n) {
    if (s.empty() || (s.size()>1 && s.front()=='0')) return false;
    const auto end=s.data()+s.size();
    const auto result=std::from_chars(s.data(),end,n);
    return result.ec==std::errc{} && result.ptr==end;
}

static Profile::Reply request(Profile& p,const std::string& id,const std::string& line) {
    if (line=="GET") return {"ok"};
    if (line.empty() || line.front()==' ' || line.back()==' ' ||
        line.find("  ")!=std::string::npos) return {"syntax"};
    for (unsigned char c:line) if (c<32 || c>126) return {"syntax"};
    std::istringstream input(line);
    std::string ver,session,rev,op,a,b,extra;
    unsigned revision=0,period=0,age=0;
    if (!(input>>ver>>session>>rev>>op)) return {"syntax"};
    if (ver!="RNP1") return {"version"};
    if (id!=session) return {"session"};
    if (!number(rev,revision)) return {"revision"};
    if (op=="SET" && (!(input>>a>>b) || !number(a,period) || !number(b,age)))
        return {"arguments"};
    if (input>>extra) return {"arguments"};
    return p.apply(revision,op,period,age);
}

int main() try {
#ifdef _WIN32
    if (_setmode(_fileno(stdin),_O_BINARY)<0 || _setmode(_fileno(stdout),_O_BINARY)<0) return 2;
#endif
    Profile p;
    std::random_device random;
    std::ostringstream tag;
    for (int i=0;i<4;++i) tag<<std::hex<<std::setw(8)<<std::setfill('0')<<std::uint32_t(random());
    const auto session=tag.str();
    auto emit=[&](Profile::Reply r) {
        std::cout<<"{\"schema\":\"RNP1\",\"session\":\""<<session<<"\",\"runtime\":\""
            <<rove::version<<"\",\"api\":"<<rove::api_version<<",\"revision\":"<<p.revision()
            <<",\"status\":\""<<r.status<<"\",\"state\":\""<<rove::label(p.node().state)
            <<"\",\"period_ms\":"<<p.node().period_ms<<",\"max_age_ms\":"<<p.age_ms()
            <<",\"sequence\":"<<p.sequence();
        if (r.sample) {
            const auto& s=*r.sample;
            std::cout<<",\"event\":\""<<(r.late?"late":"measurement")
                <<"\",\"variance_C2\":"<<s.variance<<",\"row\":\"RN1 lab 1 "<<s.sequence
                <<' '<<s.stamp_ns<<' '<<r.visible<<' '<<std::llround(s.celsius*1000)<<"\"";
        }
        std::cout<<"}\n"<<std::flush;
        if (!std::cout) throw std::runtime_error("unknown");
    };
    emit({"ready"});
    char raw[161];
    while (std::cin.getline(raw,sizeof raw)) {
        if (std::cin.eof()) return 2;
        std::string line(raw,static_cast<std::size_t>(std::cin.gcount()-1));
        if (!line.empty() && line.back()=='\r') line.pop_back();
        emit(request(p,session,line));
    }
    return std::cin.eof() && !std::cin.gcount() ? 0 : 2;
} catch (...) { return 3; }
