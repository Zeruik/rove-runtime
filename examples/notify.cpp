// SPDX-License-Identifier: MIT
#include <rove/notice.hpp>
#include <rove/display.hpp>
#include <charconv>
#include <iostream>
#include <string_view>
#include <fcntl.h>
#include <cstdlib>
#include <cerrno>
#include <cstdio>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <sys/stat.h>
#include <io.h>
#else
#include <unistd.h>
#endif

namespace {
using namespace rove::notice::v1;
using namespace rove;
constexpr U ms=1000000, step=100*ms, age=350*ms, lease=2100*ms, cap=936;
constexpr double tolerance=0.25;
enum class Output { text, events, record };
void require(bool ok) {
    if (!ok) throw std::runtime_error("incomplete or invalid stream");
}
void binary(bool input) {
#ifdef _WIN32
    require(_setmode(_fileno(input ? stdin : stdout),_O_BINARY)!=-1);
#else
    (void)input;
#endif
}

struct Trace {
    Stream state;
    explicit Trace(bool velocity) : state(cap,velocity) {}
    std::array<Frame,cap/72> frames{};
    void emit(Event e) {
        auto f=encode(e);
        auto i=state.bytes()/72;
        require(i<frames.size() && state.consume(f).has_value());
        frames[i]=f;
    }
};

void describe(const Event& e) {
    std::cout<<"  "<<e.at<<" ns  ";
    switch (e.kind) {
        case Kind::intent:
            std::cout<<"intent "<<(e.flag ? "velocity v1" : "hold")<<" | cap "<<e.reference<<" B";
            break;
        case Kind::notice: std::cout<<"notice -> measurement #"<<e.reference; break;
        case Kind::hint:
            std::cout<<"hint from #"<<e.reference<<" for "<<e.target<<" ns = "<<e.value
                     <<" +/- "<<e.width<<" (display only)";
            break;
        case Kind::correction:
            std::cout<<"correction of #"<<e.reference<<" with #"<<e.reference+1
                     <<" | residual "<<e.value;
            break;
        case Kind::invalidate: std::cout<<"invalidate hint from #"<<e.reference; break;
        case Kind::close: std::cout<<(e.flag ? "expired" : "cancelled"); break;
    }
    std::cout<<"\n";
}

void inspect() {
    binary(true);
    Stream receiver(cap,true); // Explicit offline inspection, no display grant or action.
    Frame f{};
    std::array<Event,cap/72> verified{};
    std::size_t count=0;
    while (wire::read_block(std::cin,f)) {
        auto e=receiver.consume(f);
        require(e && count<verified.size());
        verified[count++]=*e;
    }
    require(receiver.complete());
    for (std::size_t i=0;i<count;i++) describe(verified[i]);
    std::cout<<"Verified RDN1 | "<<receiver.bytes()<<" B\n";
}

template<class Block> void send(const Block& b) {
    std::cout.write(reinterpret_cast<const char*>(b.data()),b.size());
}

// One trusted local working directory. Never truncate an existing recording.
#ifdef ROVE_SAVE_TEST
bool fault(std::string_view name) {
    auto value=std::getenv("ROVE_INJECT_SAVE");
    return value && name==value;
}
#endif
void save_record(const std::array<wire::Frame,20>& records) {
    auto header=wire::record_header(records.size());
    std::array<Byte,976> bytes{};
    auto next=std::copy(header.begin(),header.end(),bytes.begin());
    for (const auto& frame:records) next=std::copy(frame.begin(),frame.end(),next);
    std::string part;
    int fd=-1;
    for (int attempt=0;attempt<64;++attempt) {
#ifdef _WIN32
        auto pid=GetCurrentProcessId();
#else
        auto pid=getpid();
#endif
        part="room.rvr."+std::to_string(pid)+"."+std::to_string(attempt)+".part";
#ifdef _WIN32
        fd=_open(part.c_str(),_O_WRONLY|_O_BINARY|_O_CREAT|_O_EXCL,_S_IREAD|_S_IWRITE);
#else
        fd=open(part.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
#endif
        if (fd>=0 || errno!=EEXIST) break;
    }
    if (fd<0) throw std::runtime_error("cannot create a private staging file");
    std::size_t done=0;
    while (done<bytes.size()) {
        auto count=bytes.size()-done;
#ifdef ROVE_SAVE_TEST
        if (done && fault("interrupt")) std::_Exit(71);
        if (done && fault("full")) break;
        if (fault("short") || fault("full") || fault("interrupt")) count=std::min(count,std::size_t{61});
#endif
#ifdef _WIN32
        auto n=_write(fd,bytes.data()+done,static_cast<unsigned>(count));
#else
        auto n=write(fd,bytes.data()+done,count);
#endif
        if (n<0 && errno==EINTR) continue;
        if (n<=0) break;
        done+=static_cast<std::size_t>(n);
    }
#ifdef _WIN32
    bool ok=done==bytes.size() && _commit(fd)==0;
    int closed=_close(fd);
#else
    bool ok=done==bytes.size() && fsync(fd)==0;
    int closed=close(fd);
#endif
#ifdef ROVE_SAVE_TEST
    if (fault("sync")) ok=false;
    if (fault("close")) closed=-1;
    if (fault("before")) std::_Exit(72);
#endif
    if (!ok || closed!=0) {
        std::remove(part.c_str());
        throw std::runtime_error("record write or sync failed; check free space and retry");
    }
#ifdef _WIN32
    bool published=MoveFileExA(part.c_str(),"room.rvr",MOVEFILE_WRITE_THROUGH)!=0;
#else
    // A same-directory hard link is exclusive even on DrvFS without renameat2 flags.
    bool published=link(part.c_str(),"room.rvr")==0;
    if (published && std::remove(part.c_str())!=0)
        std::cerr<<"room.rvr complete; staging link retained, do not edit it\n";
#endif
    if (!published) {
        std::remove(part.c_str());
        throw std::runtime_error("cannot publish room.rvr exclusively; check directory and existing recording");
    }
#ifdef ROVE_SAVE_TEST
    if (fault("after")) std::_Exit(73);
#endif
}

void room(bool velocity,U budget,Output mode,bool save,U focus) {
    Trace trace(velocity);
    display::Panel<1,1> panel(step);
    auto ticket=panel.subscribe({0,age,velocity,tolerance},{0,lease,age,velocity,tolerance}).value();
    trace.emit({Kind::intent,static_cast<Byte>(velocity),0,1,budget,0,age,lease,
                tolerance,velocity?tolerance:0});
    InlineRuntime bus;
    auto w=bus.add_node("/room"), r=bus.add_node("/recorder");
    auto topic=bus.advertise(w,"/temperature");
    auto archive=bus.subscribe(r,"/temperature",1,Overflow::reject);
    bus.transition(w,State::active);
    bus.transition(r,State::active);
    std::array<wire::Frame,20> records{};
    std::array<const char*,20> reasons{};
    std::optional<double> previous,notified;
    std::optional<display::Hint> pending;
    bool stopped=false;
    for (U i=1;i<=records.size();i++) {
        const U t=i*step, now=t+8*ms;
        Temperature x{i,t,i<=7?20+0.125*double(i):23,0.04};
        require(bus.publish(topic,x)==Result::accepted);
        auto actual=bus.take(archive).value();
        records[i-1]=wire::encode(wire::Kind::temperature,actual);
        auto& why=reasons[i-1];
        if (i==20) {
            why="reader revoked";
            require(!panel.read(ticket));
            continue;
        }
        require(panel.advance(now));
        if (i==5) {
            require(panel.gap(0));
            if (pending) trace.emit({Kind::invalidate,0,0,1,pending->source,now,pending->target});
            pending.reset();
            previous.reset();
            why="display gap | hold last fresh measurement";
            continue;
        }
        const double value=actual.celsius;
        require(panel.observe({0,i,t,t+3*ms,now,value}));
        if (pending) {
            const double residual=value-pending->estimate;
            trace.emit({Kind::correction,0,0,1,pending->source,now,pending->target,0,residual});
            stopped=std::abs(residual)>tolerance;
            pending.reset();
        }
        why=stopped ? "miss | hints disabled" : "hold";
        if (!previous || !notified || std::abs(value-*notified)>=tolerance) {
            if (trace.state.room(Kind::notice)) {
                trace.emit({Kind::notice,0,0,1,i,now,t});
                notified=value;
            } else why=stopped ? "miss | hints disabled | notice budget exhausted" : "notice budget exhausted";
        }
        if (velocity && previous && !stopped && value!=*previous &&
            std::abs(value-*previous)<=tolerance) {
            if (trace.state.room(Kind::hint)) {
                display::Hint h{0,i,now,t+step,t+step+45*ms,value+(value-*previous),tolerance,1};
                require(panel.offer(ticket,h));
                trace.emit({Kind::hint,0,0,1,i,now,h.target,h.expiry,h.estimate,h.width});
                pending=h;
                why="velocity | settlement reserved";
                require(panel.advance(h.target) && panel.read(ticket)->speculative);
            } else why="hold | insufficient hint and settlement budget";
        }
        previous=value;
        if (i==19) {
            require(!pending && panel.revoke(ticket));
            trace.emit({Kind::close,0,0,1,0,now});
        }
    }
    require(trace.state.complete() && trace.state.bytes()<=budget);
    // Finish the independent in-memory record before writing to a potentially slow pipe.
    if (save) save_record(records);
    if (mode==Output::record) {
        binary(false);
        send(wire::record_header(records.size()));
        for (auto& f:records) send(f);
    } else if (mode==Output::events) {
        binary(false);
        for (U j=0;j<trace.state.bytes()/72;j++) send(trace.frames[j]);
    } else {
        std::cout<<"Rove | simulated room | Celsius | 100 ms | no devices\n";
        Stream reader(cap,velocity);
        U j=0;
        describe(reader.consume(trace.frames[j++]).value());
        for (std::size_t i=0;i<records.size();i++) {
            auto x=wire::decode(records[i]).sample;
            const bool show=!focus || focus==x.sequence;
            if (show) std::cout<<"Measured #"<<x.sequence<<" = "<<x.celsius<<" C | "<<reasons[i]<<"\n";
            while (j<trace.state.bytes()/72 && wire::get(trace.frames[j].data()+28,8)==x.stamp_ns+8*ms) {
                auto e=reader.consume(trace.frames[j++]).value();
                if (show) describe(e);
            }
        }
        require(reader.complete());
        std::cout<<"20 measurements | RVR1 976 B | RDN1 "<<reader.bytes()<<"/"<<budget<<" B\n";
    }
}
} // namespace

int main(int argc,char** argv) {
    try {
        if (argc==2 && std::string_view(argv[1])=="--version") {
            std::cout<<rove::version<<"\n";
        } else if (argc==2 && std::string_view(argv[1])=="--help") {
            std::cout<<"Rove Runtime "<<rove::version<<" | TechABJ <zeruik@qq.com>\n";
            std::cout<<"rove-notify [--velocity] [--budget 144..936] [--at 1..20] [--save] [--events | --record]\n"
                     <<"Default: local simulated room, no hints. --save creates room.rvr exclusively.\n"
                     <<"--events writes binary RDN1. --record writes binary RVR1.\n"
                     <<"rove-notify --inspect reads a finite binary RDN1 stream from stdin.\n";
        } else if (argc==2 && std::string_view(argv[1])=="--inspect") inspect();
        else {
            bool velocity=false,limited=false,save=false;
            U budget=cap,focus=0;
            Output mode=Output::text;
            for (int i=1;i<argc;i++) {
                std::string_view arg(argv[i]);
                if (arg=="--velocity" && !velocity) velocity=true;
                else if (arg=="--save" && !save) save=true;
                else if (arg=="--events" && mode==Output::text) mode=Output::events;
                else if (arg=="--record" && mode==Output::text) mode=Output::record;
                else if (arg=="--at" && !focus && i+1<argc) {
                    std::string_view input(argv[++i]);
                    auto end=input.data()+input.size();
                    auto result=std::from_chars(input.data(),end,focus);
                    require(result.ec==std::errc{} && result.ptr==end && focus>0 && focus<=20);
                }
                else if (arg=="--budget" && !limited && i+1<argc) {
                    limited=true;
                    std::string_view input(argv[++i]);
                    auto end=input.data()+input.size();
                    auto result=std::from_chars(input.data(),end,budget);
                    require(result.ec==std::errc{} && result.ptr==end && budget>=144 && budget<=cap);
                } else throw std::invalid_argument("options");
            }
            require(!focus || mode==Output::text);
            room(velocity,budget,mode,save,focus);
        }
        std::cout.flush();
        require(bool(std::cout));
        return 0;
    } catch (const std::exception& e) {
        std::cerr<<"rove-notify: "<<e.what()<<"\nusage: rove-notify [--save] [--velocity] [--budget 144..936] [--at 1..20]"
                 <<" [--events | --record] OR rove-notify --inspect\n";
        return 2;
    }
}
