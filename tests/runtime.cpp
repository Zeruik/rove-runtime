// SPDX-License-Identifier: MIT
#include <rove/wire.hpp>
#include "../src/paths.hpp"
#include <iostream>
#include <limits>
#include <sstream>

using namespace rove;
namespace {
unsigned checked = 0;
#define CHECK(expr) do { ++checked; if (!(expr)) throw std::logic_error(#expr); } while(false)
template<class Fn> void rejects(Fn f) {
    ++checked;
    try { f(); } catch (const std::exception&) { return; }
    throw std::logic_error("expected failure");
}

void graph_test() {
    Runtime r;
    CHECK(!r.next().sample);
    {
        Runtime g;
        auto n=g.add_node("/both");
        auto t=g.advertise(n,"/t");
        auto x=g.subscribe_display(n,"/t",1,Overflow::reject);
        auto y=g.subscribe(n,"/t",1,Overflow::latest);
        rejects([&]{(void)g.discard_paused(x);});
        g.transition(n,State::active);
        CHECK(g.publish(t,{1,1,20,0})==Result::accepted);
        rejects([&]{(void)g.discard_paused(x);});
        g.transition(n,State::paused);
        rejects([&]{(void)g.discard_paused(2);});
        rejects([&]{(void)g.discard_paused(y);});
        CHECK(g.inbox(y).queued()==1);
        CHECK(g.discard_paused(x)==1 && g.discard_paused(x)==0);
        CHECK(g.inbox(x).metrics().dropped==1 && !g.inbox(y).metrics().dropped);
        g.transition(n,State::active);
        CHECK(!g.take(x) && g.take(y)->sequence==1);
        g.transition(n,State::closed);
        rejects([&]{(void)g.discard_paused(y);});
    }
    for (const auto* name : {"", "/", "relative", "/bad/", "/x//y", "/../x", "/x/4x", "/a-b"})
        rejects([&]{r.add_node(name);});
    rejects([&]{r.add_node("/" + std::string(96,'a'));});
    auto w = r.add_node("/room/probe");
    auto a = r.add_node("/room/a");
    auto b = r.add_node("/room/b");
    CHECK(r.discover("/room/a") == a);
    CHECK(r.node_count() == 3);
    rejects([&]{r.add_node("/room/a");});
    rejects([&]{r.discover("/room/missing");});
    rejects([&]{r.transition(a,State::paused);});
    rejects([&]{r.period(a,0);});
    rejects([&]{r.period(a,60001);});
    r.period(a,60000);
    CHECK(r.node(a).period_ms == 60000);
    CHECK(!r.health("/room/a",1).success);
    CHECK(r.health("/missing",2).message == "not_found");
    rejects([&]{r.health("/room/a",0);});

    const auto path = r.advertise(w,"/temp");
    rejects([&]{r.advertise(a,"/temp");});
    rejects([&]{r.subscribe(a,"/temp",0,Overflow::latest);});
    rejects([&]{r.subscribe(a,"/temp",4097,Overflow::latest);});
    rejects([&]{r.subscribe(a,"/absent",1,Overflow::latest);});
    rejects([&]{r.subscribe(a,"/temp",1,static_cast<Overflow>(2));});
    CHECK(!r.reader_count() && r.topic(path).readers.empty());
    auto left = r.subscribe(a,"/temp",1,Overflow::latest);
    auto right = r.subscribe(b,"/temp",1,Overflow::reject);
    CHECK(r.topic_count() == 1 && r.reader_count() == 2);
    auto x = Temperature{1,10,22.5,0.04};
    CHECK(r.publish(path,x) == Result::inactive);
    r.transition(w,State::active);
    CHECK(r.publish(path,x) == Result::no_reader);
    r.transition(a,State::active);
    r.transition(b,State::active);
    CHECK(r.health("/room/a",3).request == 3 && r.health("/room/a",3).success);
    rejects([&]{r.transition(a,State::active);});
    CHECK(r.publish(path,x) == Result::accepted);
    x.celsius = -999.0;
    CHECK(r.publish(path,x) == Result::invalid);
    const Temperature y{2,20,21.0,0};
    CHECK(r.publish(path,y) == Result::full);
    CHECK(r.inbox(left).metrics().dropped == 0 && r.inbox(right).metrics().rejected == 1);
    auto l = r.next(), rr = r.next();
    CHECK(l.reader == left && rr.reader == right && l.sample == rr.sample);
    CHECK(l.sample->celsius == 22.5 && l.sample->sequence == 1);
    CHECK(r.publish(path,y) == Result::accepted);
    CHECK(r.publish(path,y) == Result::out_of_order);
    CHECK(r.publish(path,{3,19,22,0}) == Result::out_of_order);
    r.transition(b,State::paused);
    CHECK(!r.take(right));
    CHECK(r.publish(path,{4,40,22,0}) == Result::accepted);
    CHECK(r.topic(path).gaps == 1);
    CHECK(r.inbox(left).metrics().dropped == 1);
    r.transition(b,State::active);
    CHECK(r.next().sample->sequence == 4);
    CHECK(r.next().sample->sequence == 2);
    CHECK(!r.next().sample);
    CHECK(r.publish(path,{5,40,23,0}) == Result::accepted);
    r.transition(a,State::closed);
    CHECK(r.inbox(left).metrics().dropped == 2);
    CHECK(r.inbox(left).queued() == 0);
    rejects([&]{r.transition(a,State::active);});
    rejects([&]{r.period(a,1);});
    rejects([&]{r.subscribe(a,"/temp",1,Overflow::reject);});
    r.transition(w,State::closed);
    CHECK(r.publish(path,{6,60,23,0}) == Result::inactive);
    CHECK(r.take(right)->sequence == 5);
    CHECK(!r.take(right));
    CHECK(std::string(label(r.node(w).state)) == "closed");
}

void bounds_test() {
    for (const auto* name : {"//host/path", "\\\\?\\C:\\path", "\\\\.\\device", "NUL.rvr",
                             "a/b/CON .rvr", "lPt3.x", "foo:stream", "bad/COM1.ext", "C:drive",
                             "aux.rvr", "com\xc2\xb9.rvr", "prn/log", "CONOUT$.rvr"})
        CHECK(!platform::windows_file_name(name));
    for (const auto* name : {"C:/work/room.rvr", "sub dir/test.rvr", "../file.rvr", "comet.rvr"})
        CHECK(platform::windows_file_name(name));
    Runtime r;
    for (unsigned i=0; i<64; ++i) r.add_node("/n"+std::to_string(i));
    rejects([&]{r.add_node("/overflow");});
    for (unsigned i=0; i<64; ++i) r.advertise(0,"/t"+std::to_string(i));
    rejects([&]{r.advertise(0,"/overflow");});
    for (unsigned i=0; i<128; ++i) r.subscribe(1,"/t0",1,Overflow::reject);
    rejects([&]{r.subscribe(1,"/t0",1,Overflow::latest);});
    SimClock c;
    c.advance(max_time); CHECK(c.now() == max_time);
    rejects([&]{c.advance(1);});
    SamplingJob task(2);
    rejects([&]{task.step(0);});
    CHECK(task.step(1).stamp_ns == 1000000);
    CHECK(task.progress() == 1);
    task.cancel(); task.cancel();
    CHECK(task.state() == JobState::cancelled);
    rejects([&]{task.step(5);});
    SamplingJob end(1);
    end.step(1); end.cancel();
    CHECK(end.state() == JobState::completed);
    rejects([&]{end.step(1);});
    rejects([]{SamplingJob bad(0);});
    rejects([]{SamplingJob bad(100001);});
}

template<class Graph>
void batch_test() {
    Graph r;
    auto tx = r.add_node("/simulation/source");
    auto a = r.add_node("/simulation/reader_a");
    auto b = r.add_node("/simulation/reader_b");
    auto path = r.advertise(tx,"/simulation/temp");
    auto left = r.subscribe(a,"/simulation/temp",3,Overflow::reject);
    auto right = r.subscribe(b,"/simulation/temp",2,Overflow::latest);
    for (auto id : {tx,a,b}) r.transition(id,State::active);
    std::array<typename Graph::Delivery,3> out{};
    CHECK(r.next_batch(out) == 0);
    for (std::uint64_t i=1; i<=3; ++i) {
        Temperature src{i,100*i,21.0,0.04};
        CHECK(r.publish(path,src) == Result::accepted);
        src.celsius = -300;
    }
    CHECK(r.publish(path,{4,400,22,0.04}) == Result::full);
    CHECK(r.inbox(right).metrics().dropped == 1);
    CHECK(r.next_batch(out) == 3);
    CHECK(out[0].reader == left && out[0].sample->sequence == 1 && out[0].sample->celsius == 21);
    CHECK(out[1].reader == right && out[1].sample->sequence == 2);
    CHECK(out[2].reader == left && out[2].sample->sequence == 2);
    CHECK(r.publish(path,{4,400,22,0.04}) == Result::accepted);
    CHECK(r.next_batch(out) == 3);
    CHECK(out[0].reader == right && out[0].sample->sequence == 3);
    CHECK(out[1].reader == left && out[1].sample->sequence == 3);
    CHECK(out[2].reader == right && out[2].sample->sequence == 4);
    CHECK(r.next_batch(out) == 1 && out[0].reader == left && out[0].sample->sequence == 4);
    CHECK(r.next_batch(out) == 0);
    CHECK(r.topic(path).accepted == 4 && r.topic(path).rejected == 1);
    CHECK(r.inbox(left).metrics().delivered == 4 && r.inbox(right).metrics().delivered == 3);
    r.transition(b,State::paused);
    CHECK(r.publish(path,{5,500,23,0}) == Result::accepted);
    CHECK(r.inbox(right).queued() == 0);
    r.transition(a,State::closed);
    CHECK(r.inbox(left).metrics().dropped == 1 && r.next_batch(out) == 0);
}

struct External {
    std::uint64_t index, ns;
    std::string label;
};
struct ExternalTraits {
    static bool valid(const External& x) { return x.label == "sim"; }
    static std::uint64_t sequence(const External& x) { return x.index; }
    static std::uint64_t stamp_ns(const External& x) { return x.ns; }
};
struct ThrowOnFirst : SharedStorage<External> {
    static Sample capture(const External& x) {
        static bool fail = true;
        if (fail) { fail = false; throw std::bad_alloc(); }
        return std::make_shared<const External>(x);
    }
};
void extension_test() {
    TypedRuntime<External,ExternalTraits,ThrowOnFirst> r;
    auto tx = r.add_node("/test"), rx = r.add_node("/rx");
    auto path = r.advertise(tx,"/t");
    auto a = r.subscribe(rx,"/t",1,Overflow::latest);
    auto b = r.subscribe(rx,"/t",1,Overflow::reject);
    r.transition(tx,State::active);
    r.transition(rx,State::active);
    CHECK(r.publish(path,{0,1,"sim"}) == Result::invalid);
    CHECK(r.publish(path,{max_sequence+1,1,"sim"}) == Result::invalid);
    CHECK(r.publish(path,{1,max_time+1,"sim"}) == Result::invalid);
    CHECK(r.publish(path,{1,1,"other"}) == Result::invalid);
    rejects([&]{r.publish(path,{1,1,"sim"});});
    CHECK(!r.topic(path).accepted && !r.inbox(a).queued() && !r.inbox(b).queued());
    External x{1,1,"sim"};
    CHECK(r.publish(path,x) == Result::accepted);
    x.label = "changed";
    auto one = r.take(a);
    auto two = r.take(b);
    CHECK(one == two && one->label == "sim");
    CHECK(r.publish(path,{1,1,"sim"}) == Result::out_of_order);
    CHECK(r.publish(path,{2,0,"sim"}) == Result::out_of_order);
    CHECK(r.publish(path,{3,2,"sim"}) == Result::accepted && r.topic(path).gaps == 1);

    InlineRuntime fast;
    auto n = fast.add_node("/room");
    auto t = fast.advertise(n,"/test");
    auto l = fast.subscribe(n,"/test",1,Overflow::reject);
    auto rr = fast.subscribe(n,"/test",1,Overflow::reject);
    fast.transition(n,State::active);
    CHECK(fast.publish(t,{1,1,20,0}) == Result::accepted);
    auto copy = fast.take(l);
    copy->celsius = 144;
    CHECK(fast.take(rr)->celsius == 20 && copy->celsius == 144);
}

void wire_test() {
    using namespace wire;
    const auto* check = reinterpret_cast<const Byte*>("123456789");
    CHECK(crc(check,9) == 0xcbf43926u);
    auto a = encode(Kind::temperature,{1,100,20,0.04});
    auto b = encode(Kind::temperature,{2,100,20.2,0});
    auto request = encode(Kind::health,{3,0,0,0});
    Session s;
    CHECK(decode(s.transact(a)).kind == Kind::ack);
    CHECK(decode(s.transact(request)).kind == Kind::ok);
    s.transact(a); s.transact(a);
    CHECK(s.retries() == 2 && s.delivered() == 1 && s.last() == 1);
    rejects([&]{s.transact(encode(Kind::temperature,{1,100,21,0.04}));});
    rejects([&]{s.transact(encode(Kind::temperature,{3,101,21,0.04}));});
    rejects([&]{s.transact(encode(Kind::temperature,{2,99,21,0.04}));});
    CHECK(decode(s.transact(b)).sample.sequence == 2);
    rejects([&]{s.transact(a);});
    rejects([&]{s.transact(encode(Kind::ack,{3,101,20,0}));});
    CHECK(s.last() == 2);
    Session resumed(max_sequence-1,max_time);
    resumed.transact(encode(Kind::temperature,{max_sequence,max_time,10000,1e12}));
    CHECK(resumed.last() == max_sequence);
    rejects([&]{resumed.transact(a);});
    rejects([]{Session invalid(0,1);});
    rejects([]{encode(Kind::health,{1,0,-0.0,0});});
    rejects([]{encode(Kind::temperature,{1,0,std::numeric_limits<double>::infinity(),0});});
    for (std::size_t i=0; i<a.size()*8; ++i) {
        auto bad = a;
        bad[i/8] ^= Byte(1U << (i%8));
        rejects([&]{decode(bad);});
    }
    const auto h = record_header(2);
    std::string buf;
    for (auto f : {std::string(h.begin(),h.end()),std::string(a.begin(),a.end()),
                  std::string(b.begin(),b.end())}) buf += f;
    std::istringstream good(buf);
    CHECK(read_record(good).size() == 2);
    for (std::size_t n=0; n<buf.size(); ++n) {
        std::istringstream short_file(buf.substr(0,n));
        rejects([&]{read_record(short_file);});
    }
    std::istringstream suffix(buf + '!');
    rejects([&]{read_record(suffix);});
}
} // namespace
int main() {
    try {
        graph_test();
        batch_test<Runtime>();
        batch_test<InlineRuntime>();
        extension_test();
        bounds_test();
        wire_test();
        std::cout << "PASS native checks=" << checked << "\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "FAIL check=" << checked << " " << e.what() << "\n";
        return 1;
    }
}
