// SPDX-License-Identifier: MIT
#include <rove/worker.hpp>
#include <rove/wake.hpp>
#include <rove/display_lease.hpp>
#include "../src/local_wait.hpp"
#include "../src/platform.hpp"
#include <atomic>
#include <iomanip>
#include <iostream>
#include <limits>
#include <mutex>

namespace {
using namespace rove;
namespace d=rove::delivery::v1;
using U=d::Time;
using Clock=std::chrono::steady_clock;
using Ns=std::chrono::nanoseconds;
constexpr U ms=1000000, lead=40*ms, step=20*ms;
constexpr U status=sizeof(d::Code)+2*sizeof(U);
struct Humidity {
    U sequence,stamp_ns;
    double percent;
    bool valid() const { return sequence && percent>=0 && percent<=100; }
};
void check(bool ok) { if(!ok) throw std::logic_error("worker invariant"); }
// One ASCII stream shared by both renderers. Only --frames enables this path.
class FrameStream {
    std::mutex gate;
public:
    template<class... Args> void line(char kind,Args... fields) {
        std::lock_guard<std::mutex> lock(gate);
        const auto precision=std::cout.precision();
        std::cout<<kind<<std::setprecision(std::numeric_limits<double>::max_digits10);
        ((std::cout<<' '<<fields),...);
        std::cout.precision(precision);
        std::cout<<'\n'<<std::flush;
        check(bool(std::cout));
    }
    static auto absolute(Clock::time_point t) {
        return std::chrono::duration_cast<Ns>(t.time_since_epoch()).count();
    }
    void sync() {
        for(unsigned i=0;i<8;++i) {
            std::string command;
            check(std::getline(std::cin,command) && command=="sync");
            line('S',absolute(Clock::now()));
        }
    }
};
bool paused(unsigned k) {
    return (k>=9 && k<=19)||(k>=27 && k<=29)||(k>=35 && k<=42);
}
struct Reader {
    U stale{},spikes{},bytes{},last{},lost{};
    std::vector<U> ages;
    void report(U n) {
        std::sort(ages.begin(),ages.end());
        auto p=[&](U rank){return ages.empty()?0:ages[(rank*ages.size()+99)/100-1];};
        check(n>=last && ages.size()+stale+lost==last);
        std::cout<<"{\"live\":"<<ages.size()<<",\"stale\":"<<stale<<",\"gaps\":"<<lost
                 <<",\"tail\":"<<n-last<<",\"spikes\":"<<spikes<<",\"bytes\":"<<bytes
                 <<",\"p95_ns\":"<<p(95)<<",\"p99_ns\":"<<p(99)<<"}";
    }
};
struct Request {
    U seq;
    const char* result;
    U capture,arrival;
    bool fallback;
};

// Independently scheduled software surface, separate from the slow subscriber.
template<class T> class Surface {
    struct Event {
        const char* kind;
        U seq,stamp,deadline,observed,committed;
    };
    const Clock::time_point origin;
    FrameStream* const frames;
    static constexpr char channel=std::is_same_v<T,Temperature>?'t':'h';
    d::WorkerInbox<T,1,0> inbox;
    d::WorkerSignal changed;
    d::DisplayLease<T> slot{45*ms};
    std::vector<Event> events;
    U offers{},busy{},replies{},payloads{},overwritten{},expiries{};
    std::exception_ptr failure;
    std::thread thread;
    U now() const { return std::chrono::duration_cast<Ns>(Clock::now()-origin).count(); }
    void run() {
        U seen=0,seq=0,stamp=0;
        bool block=true;
        for(;;) {
            auto due=slot.deadline();
            auto limit=due?origin+Ns(due):Clock::now()+std::chrono::seconds(3);
            auto wake=changed.wait_until(seen,limit);
            auto ack=now();
            if(due && ack>=due) {
                check(slot.advance(ack)==d::Paint::expired);
                const auto cleared=now();
                ++expiries;
                events.push_back({"clear",seq,stamp,due,ack,cleared});
                if(frames) frames->line('C',channel);
            }
            if(wake.reason==d::Wake::timeout) continue;
            if(wake.reason!=d::Wake::ready) {
                slot.revoke();
                events.push_back({"revoked",0,0,0,ack,now()});
                if(frames) frames->line('C',channel);
                check(wake.reason==d::Wake::cancelled);
                return;
            }
            seen=wake.generation;
            auto r=inbox.read();
            if(r.code==d::Code::denied) continue;
            if(r.code==d::Code::empty) continue;
            ++replies;
            overwritten+=r.skipped;
            if(r.value) ++payloads;
            auto at=now();
            due=slot.deadline();
            if(due && at>=due) {
                check(slot.advance(at)==d::Paint::expired);
                ++expiries;
                events.push_back({"clear",seq,stamp,due,at,now()});
                if(frames) frames->line('C',channel);
                at=now();
            }
            if(slot.present(r,at)!=d::Paint::shown) {
                events.push_back({"unavailable",r.sequence,0,0,at,now()});
                if(frames) frames->line('C',channel);
                continue;
            }
            seq=r.sequence;
            stamp=r.value->stamp_ns;
            auto committed=now();
            const auto end=slot.deadline();
            if(!slot.current(committed)) {
                ++expiries;
                events.push_back({"clear",seq,stamp,end,committed,now()});
                if(frames) frames->line('C',channel);
                continue;
            }
            events.push_back({"paint",seq,stamp,end,at,committed});
            if(frames) {
                if constexpr(std::is_same_v<T,Temperature>)
                    frames->line('P',channel,seq,stamp,end,r.value->celsius);
                else frames->line('P',channel,seq,stamp,end,r.value->percent);
            }
            if(block) {
                block=false;
                const U begin=frames?now():0;
                std::this_thread::sleep_for(std::chrono::milliseconds(85));
                if(frames) frames->line('B',channel,begin,now());
            }
        }
    }
    void stop() {
        if(thread.joinable()) {
            inbox.cancel();
            changed.cancel();
            thread.join();
        }
    }
public:
    Surface(Clock::time_point start,FrameStream* stream)
        :origin(start),frames(stream),inbox({1,45*ms,max_time,false,false},origin),
         thread([this]{ try { run(); } catch(...) { failure=std::current_exception(); } }) {}
    ~Surface() { stop(); }
    void finish() { stop(); if(failure) std::rethrow_exception(failure); }
    void offer(const T& item) {
        ++offers;
        const auto result=inbox.offer(item);
        if(result==d::Offer::busy) { ++busy; return; }
        check(result==d::Offer::accepted && changed.pulse());
    }
    U bytes() const {
        return offers*(sizeof(T)+sizeof(d::Offer))+replies*status+payloads*sizeof(T)
               +expiries*3*sizeof(U);
    }
    void print() const {
        std::cout<<",\"surface\":{\"offers\":"<<offers<<",\"busy\":"<<busy
                 <<",\"replies\":"<<replies<<",\"payloads\":"<<payloads
                 <<",\"overwritten\":"<<overwritten<<",\"expiry_receipts\":"<<expiries
                 <<",\"bytes\":"<<bytes()<<",\"events\":[";
        bool comma=false;
        for(auto& e:events) {
            if(comma) std::cout<<",";
            comma=true;
            std::cout<<"[\""<<e.kind<<"\","<<e.seq<<","<<e.stamp<<","<<e.deadline
                     <<","<<e.observed<<","<<e.committed<<"]";
        }
        std::cout<<"]}";
    }
};

template<class T> class TopicRun {
    using Box=d::WorkerInbox<T,8,4>;
    using Bus=TypedRuntime<T,MessageTraits<T>,InlineStorage<T>>;
    Bus bus;
    Id topic{},recorder{},fast{},slow{};
    std::unique_ptr<Box> box;
    std::unique_ptr<Surface<T>> surface;
    const Clock::time_point start;
    std::array<T,60> archive{};
    U n{},busy{},history_bytes{};
    Reader normal,worker;
    std::vector<Request> log;
    U now() const { return std::chrono::duration_cast<Ns>(Clock::now()-start).count(); }
    static bool same(T a,T b) {
        if(a.sequence!=b.sequence || a.stamp_ns!=b.stamp_ns) return false;
        if constexpr(std::is_same_v<T,Temperature>)
            return a.celsius==b.celsius && a.variance==b.variance;
        else return a.percent==b.percent;
    }
    void receive(Reader& r,U seq,std::optional<T> item,U age,U budget) {
        check(seq>r.last && seq<=archive.size());
        if(item) {
            check(same(*item,archive[seq-1]));
            r.bytes+=sizeof(T);
        }
        if(item && age<=budget) {
            r.ages.push_back(age);
            if(&r==&worker && surface) surface->offer(*item);
            auto stamp=item->stamp_ns-lead;
            if(stamp==12*step || stamp==39*step) ++r.spikes;
        } else ++r.stale;
        r.lost+=seq-r.last-1;
        r.last=seq;
    }
public:
    TopicRun(Clock::time_point epoch,bool ordinary,const char* label):start(epoch) {
        auto source=bus.add_node("/lab/source");
        auto sink=bus.add_node("/lab/recorder");
        auto quick=bus.add_node("/lab/fast");
        topic=bus.advertise(source,label);
        recorder=bus.subscribe(sink,label,1,Overflow::reject);
        fast=bus.subscribe(quick,label,1,Overflow::latest);
        if(ordinary) {
            auto id=bus.add_node("/lab/slow");
            slow=bus.subscribe(id,label,1,Overflow::latest);
            bus.transition(id,State::active);
        } else box=std::make_unique<Box>(d::Grant{1,45*ms,max_time,true,false},epoch);
        for(auto id:{source,sink,quick}) bus.transition(id,State::active);
    }
    void start_screen(FrameStream* stream) { surface=std::make_unique<Surface<T>>(start,stream); }
    void finish_screen() { surface->finish(); }
    void emit(unsigned k) {
        T v{};
        v.sequence=n+1;
        v.stamp_ns=lead+k*step;
        const bool spike=k==12 || k==39;
        if constexpr(std::is_same_v<T,Temperature>) v.celsius=21+(spike?3:0)+n%5*0.1;
        else v.percent=45+(spike?10:0)+n%3;
        check(bus.publish(topic,v)==Result::accepted);
        auto a=bus.take(recorder);
        check(a && same(*a,v));
        archive[n++]=*a;
        auto f=bus.take(fast);
        check(bool(f));
        receive(normal,n,f,now()-v.stamp_ns,18*ms);
        if(box) {
            auto outcome=box->offer(*a);
            if(outcome==d::Offer::busy) ++busy;
            else check(outcome==d::Offer::accepted);
        }
    }
    void baseline() {
        if(auto item=bus.take(slow))
            receive(worker,item->sequence,item,now()-item->stamp_ns,45*ms);
    }
    // The accepted offer publishes prior immutable archive cells via the inbox mutex.
    // Only the test oracle reads them. No fallback reads from the recorder.
    void poll(unsigned uptake,unsigned& ordinal) {
        auto r=box->read();
        if(r.code==d::Code::empty) return;
        const auto arrived=now();
        check((r.code==d::Code::live && r.value) || (r.code==d::Code::stale && !r.value));
        const auto first=worker.last+1;
        worker.bytes+=status;
        receive(worker,r.sequence,r.value,arrived-archive.at(r.sequence-1).stamp_ns,45*ms);
        for(U q=first;q<r.sequence;++q) {
            bool select=uptake==100 || (uptake==50 && ordinal%2==0);
            ++ordinal;
            if(!select) continue;
            auto h=box->recover(q);
            const U end=now();
            const char* result="history";
            history_bytes+=sizeof(q)+status;
            if(h.code==d::Code::history) {
                check(h.value && same(*h.value,archive.at(q-1)));
                history_bytes+=sizeof(T);
            } else {
                check(!h.value);
                if(h.code==d::Code::limited) result="limited";
                else if(h.code==d::Code::evicted) result="evicted";
                else if(h.code==d::Code::missing) result="missing";
                else throw std::logic_error("unexpected history result");
            }
            bool fallback=!h.value && r.value && box->fresh(r.sequence);
            log.push_back({q,result,archive[q-1].stamp_ns,end,fallback});
        }
    }
    U handoff() const { return box?n*(sizeof(T)+sizeof(d::Offer)):0; }
    U total() const { return n*sizeof(T)+handoff()+worker.bytes+normal.bytes+history_bytes+(surface?surface->bytes():0); }
    void report(U expected) {
        check(n==expected);
        std::cout<<"{\"samples\":"<<n<<",\"archive_B\":"<<n*sizeof(T)<<",\"handoff_B\":"<<handoff()
                 <<",\"inbox_B\":"<<(box?sizeof(Box):0)<<",\"busy\":"<<busy<<",\"fast\":";
        normal.report(n);
        std::cout<<",\"slow\":";
        worker.report(n);
        std::cout<<",\"history_B\":"<<history_bytes<<",\"requests\":[";
        bool comma=false;
        for(auto& r:log) {
            if(comma) std::cout<<",";
            comma=true;
            std::cout<<"["<<r.seq<<",\""<<r.result<<"\","<<r.capture<<","<<r.arrival<<","<<r.fallback<<"]";
        }
        std::cout<<"]";
        if(surface) surface->print();
        std::cout<<"}";
    }
};
struct Timing {
    std::array<U,60> ready{},woke{},done{};
    U idle_checks{},idle_elapsed{},checks{};
    double idle_cpu{};
    void idle(bool event) {
        platform::LocalWait timer(true);
        std::atomic<unsigned> tick{0};
        auto before=platform::cpu_seconds();
        auto start=Clock::now();
        auto deadline=start+std::chrono::seconds(2);
        if(event) {
            d::WorkerSignal signal;
            ++idle_checks;
            check(signal.wait_until(0,deadline).reason==d::Wake::timeout);
        } else {
            while(Clock::now()<deadline) {
                ++idle_checks;
                check(tick.load()==0);
                timer.until(Clock::now()+Ns(ms));
            }
        }
        idle_elapsed=std::chrono::duration_cast<Ns>(Clock::now()-start).count();
        idle_cpu=platform::cpu_seconds()-before;
    }
    void print() const {
        std::cout<<",\"idle_ns\":"<<idle_elapsed<<",\"idle_cpu_s\":"<<idle_cpu
                 <<",\"idle_checks\":"<<idle_checks<<",\"checks\":"<<checks<<",\"ticks\":[";
        for(unsigned k=0;k<60;++k) {
            if(k) std::cout<<",";
            std::cout<<"["<<lead+k*step<<","<<ready[k]<<","<<woke[k]<<","<<done[k]<<"]";
        }
        std::cout<<"]";
    }
};
}

int main(int argc,char** argv) try {
    if(argc==2 && std::string(argv[1])=="--version") {
        std::cout<<rove::version<<"\nTechABJ <zeruik@qq.com>\n";
        return 0;
    }
    const bool frames=argc>2 && std::string(argv[argc-1])=="--frames";
    const bool screen=frames || (argc>2 && std::string(argv[argc-1])=="--screen");
    if(screen) --argc;
    std::string mode=argc>=2?argv[1]:"";
    const std::string backend=argc>=3?argv[2]:"--poll";
    const bool event=backend=="--event", profile=argc==4 && std::string(argv[3])=="--profile";
    const bool ordinary=mode=="ordinary";
    if((mode!="0" && mode!="50" && mode!="100" && !ordinary) || argc>4 ||
       (ordinary && argc!=2) || (!event && backend!="--poll") || (argc==4 && !profile)) {
        std::cout<<"rove-worker ordinary | 0|50|100 [--poll|--event [--profile]] (append --screen or --frames)\n"
                 <<"Synthetic room. Select ordinary or history request percentage.\n"
                 <<"--frames streams a display trace with 8 sync lines on stdin before and after the JSON.\n"
                 <<"--profile adds 2 s idle measurement and raw batch timing.\n";
        return mode=="--help"?0:2;
    }
    const unsigned uptake=mode=="100"?100:mode=="50"?50:0;
    Timing timing;
    if(profile) timing.idle(event);
    std::unique_ptr<d::WorkerSignal> signal;
    if(event) signal=std::make_unique<d::WorkerSignal>();
    FrameStream stream;
    if(frames) stream.sync();
    auto origin=Clock::now();
    if(frames) stream.line('O',FrameStream::absolute(origin));
    auto now=[&]() -> U { return std::chrono::duration_cast<Ns>(Clock::now()-origin).count(); };
    TopicRun<Temperature> temp(origin,ordinary,"/lab/temperature");
    TopicRun<Humidity> rh(origin,ordinary,"/lab/humidity");
    platform::LocalWait timer(true);
    std::atomic<unsigned> tick{0};
    std::atomic<bool> stop{false};
    std::exception_ptr failure;
    std::thread consumer;
    auto cpu=platform::cpu_seconds();
    if(screen) {
        temp.start_screen(frames?&stream:nullptr);
        rh.start_screen(frames?&stream:nullptr);
    }
    if(!ordinary) consumer=std::thread([&] {
        try {
            platform::LocalWait wake(!event);
            unsigned seen=0,ordinal=0;
            while(!stop.load()) {
                ++timing.checks;
                unsigned current;
                if(event) {
                    auto r=signal->wait_until(seen,Clock::now()+std::chrono::seconds(3));
                    if(r.reason==d::Wake::cancelled || r.reason==d::Wake::failed) {
                        if(stop.load()) break;
                        throw std::runtime_error("worker_signal_closed");
                    }
                    if(r.reason!=d::Wake::ready) throw std::runtime_error("worker_timeout");
                    current=static_cast<unsigned>(r.generation);
                } else {
                    current=tick.load();
                    if(current==seen) {
                        wake.until(Clock::now()+Ns(ms));
                        continue;
                    }
                }
                if(profile || screen) timing.woke.at(current-1)=now();
                seen=current;
                if(!paused(current-1)) {
                    temp.poll(uptake,ordinal);
                    rh.poll(uptake,ordinal);
                }
                if(profile || screen) timing.done.at(current-1)=now();
                if(current==60) break;
            }
        } catch(...) { failure=std::current_exception(); }
    });
    try {
        for(unsigned k=0;k<60;++k) {
            timer.until(origin+Ns(lead+k*step));
            if(k<28 || k>30) {
                temp.emit(k);
                if(k%3==0) rh.emit(k);
            }
            if(screen && ordinary) timing.woke[k]=now();
            if(ordinary && !paused(k)) {
                temp.baseline();
                rh.baseline();
            }
            if(screen && ordinary) timing.done[k]=now();
            if(profile || screen) timing.ready[k]=ordinary?timing.woke[k]:now();
            if(event) check(signal->pulse());
            else tick.store(k+1);
        }
    } catch(...) {
        stop.store(true);
        if(signal) signal->fail();
        if(consumer.joinable()) consumer.join();
        throw;
    }
    if(consumer.joinable()) consumer.join();
    if(failure) std::rethrow_exception(failure);
    if(screen) {
        std::this_thread::sleep_for(std::chrono::milliseconds(90));
        temp.finish_screen();
        rh.finish_screen();
    }
    cpu=platform::cpu_seconds()-cpu;
    auto elapsed=now();
    std::cout<<"{\"mode\":\""<<mode<<"\",\"total_B\":"<<temp.total()+rh.total()
             <<",\"elapsed_ns\":"<<elapsed<<",\"cpu_s\":"<<cpu<<",\"peak_B\":"<<platform::peak_bytes();
    if(profile || event || screen) std::cout<<",\"wake\":\""<<(ordinary?"ordinary":event?"event":"poll")<<"\"";
    if(profile || screen) timing.print();
    std::cout<<",\"temperature\":";
    temp.report(57);
    std::cout<<",\"humidity\":";
    rh.report(19);
    std::cout<<"}\n";
    if(frames) {
        std::cout.flush();
        check(bool(std::cout));
        stream.sync();
    }
    return 0;
} catch(const std::exception& e) { std::cerr<<e.what()<<"\n"; return 1; }
