// SPDX-License-Identifier: MIT
#include <rove/composite.hpp>
#include <iostream>
#include <map>
#include <stdexcept>

using namespace rove::composite::v1;
namespace {
constexpr Kind T = Kind::temperature, H = Kind::humidity, P = Kind::pair;
using Temp = rove::graph::v1::Scalar<1>;
using Hum = rove::graph::v1::Scalar<2>;
void check(bool ok, int line) {
    if (!ok) throw std::logic_error("composite check at line " + std::to_string(line));
}
#define CHECK(...) check((__VA_ARGS__), __LINE__)

// Ordinary registry + DAG comparator. Same public records, no Graph implementation.
// It rescans running jobs for budgets and stores explicit prerequisite versions.
struct Registry {
    struct Entry {
        Spec spec;
        Ticket ticket;
        State state;
        Tick a, b;
    };
    Tick session, epoch = 0, rev = 0, clock = 0;
    Limits limit;
    Key a = 0, b = 0;
    std::map<Key, Device> devices;
    std::map<Key, Entry> jobs;
    Registry(Tick id, Limits l):session(id),limit(l) {}
    bool add(Key id, Kind k) {
        return id && id <= 8 && (k==T || k==H) && devices.emplace(id,Device{k}).second;
    }
    std::optional<Device> sample(Key id) const {
        if (!devices.count(id)) return {};
        auto d = devices.at(id);
        return d.online && d.until > clock ? std::optional<Device>(d) : std::nullopt;
    }
    std::optional<View> view() const {
        auto x=sample(a), y=sample(b);
        if (!x || !y) return {};
        return View{session,epoch,rev,a,b,x->value,y->value,std::min(x->until,y->until)};
    }
    Tick topology() const { return epoch; }
    Entry* task(Key id) { return jobs.count(id) ? &jobs.at(id) : nullptr; }
    bool usable(Key id) {
        auto p=task(id);
        return p && (p->state==State::pending || p->state==State::running || p->state==State::completed);
    }
    void refresh() {
        for (auto& [i,j]: jobs) if (usable(i)) {
            if (j.ticket.revision != rev) j.state=State::obsolete;
            else if (j.spec.deadline <= clock) j.state=State::expired;
        }
        for (auto& [i,j]: jobs) if (usable(i) && j.spec.kind==P) {
            if (!usable(j.spec.left) || !usable(j.spec.right) ||
                task(j.spec.left)->ticket.version!=j.a || task(j.spec.right)->ticket.version!=j.b)
                j.state=State::obsolete;
        }
    }
    void change(bool topology) {
        epoch+=topology;
        ++rev;
        refresh();
    }
    bool connect(Key id, Tick gen, bool on) {
        if (!devices.count(id)) return false;
        auto& d=devices.at(id);
        if (d.online==on || d.generation!=gen) return false;
        d=Device{d.kind,gen+1,on};
        if (id==a || id==b) change(true);
        return true;
    }
    bool bind(Tick e, Key x, Key y) {
        if (e!=epoch || (a==x && b==y)) return false;
        if (x || y) {
            if (!devices.count(x) || !devices.count(y)) return false;
            auto u=devices.at(x), v=devices.at(y);
            if (u.kind!=T || v.kind!=H || !u.online || !v.online) return false;
        }
        a=x; b=y; change(true);
        return true;
    }
    template<unsigned K>
    bool ingest(Key id, Tick gen, rove::graph::v1::Scalar<K> row, Tick end) {
        if (!devices.count(id) || !row.valid() || end<=clock || end>rove::max_time ||
            row.stamp_ns>clock) return false;
        auto& d=devices.at(id);
        if (d.generation!=gen || !d.online || d.kind!=(K==1?T:H) || row.sequence<=d.sequence)
            return false;
        d=Device{d.kind,gen,true,row.sequence,row.stamp_ns,end,row.value};
        if (id==a || id==b) change(false);
        return true;
    }
    bool advance(Tick when) {
        if (when<clock || when>rove::max_time) return false;
        auto old=view();
        clock=when;
        if (old && old->until<=clock) change(false);
        else refresh();
        return true;
    }
    unsigned count(State s, bool bytes=false) const {
        unsigned n=0;
        for (const auto& kv:jobs) if (kv.second.state==s)
            n+=bytes ? kv.second.spec.memory : 1;
        return n;
    }
    unsigned used_slots() const { return count(State::running); }
    unsigned used_memory() const { return count(State::running,true); }
    bool fits(Spec s, bool running) const {
        Tick n=1, m=s.memory;
        if (running) { n+=used_slots(); m+=used_memory(); }
        if (s.background) { n+=limit.reserved_slots; m+=limit.reserved_memory; }
        return n<=limit.slots && m<=limit.memory;
    }
    Admit submit(View v, Spec s) {
        if (!view() || v.session!=session || v.epoch!=epoch || v.revision!=rev)
            return Admit::unavailable;
        if (!s.id || s.id>16 || !s.memory || s.deadline<=clock || s.deadline>rove::max_time ||
            !s.step || s.step>100000) return Admit::invalid;
        if (task(s.id)) return Admit::duplicate;
        Tick x=0,y=0;
        if (s.kind==P) {
            if (s.step!=1 || !usable(s.left) || !usable(s.right) ||
                task(s.left)->spec.kind!=T || task(s.right)->spec.kind!=H) return Admit::invalid;
            x=task(s.left)->ticket.version;
            y=task(s.right)->ticket.version;
        } else if ((s.kind!=T && s.kind!=H) || s.left || s.right) return Admit::invalid;
        if (!fits(s,false)) return Admit::fallback;
        if (count(State::pending)+s.background>=limit.pending) return Admit::full;
        jobs.emplace(s.id,Entry{s,{session,epoch,rev,s.id,1},State::pending,x,y});
        return Admit::ok;
    }
    bool match(Ticket t) {
        return usable(t.id) && t.session==session && t.epoch==epoch && t.revision==rev &&
               task(t.id)->ticket.version==t.version;
    }
    bool edit(Ticket t, unsigned step) {
        if (!match(t)) return false;
        auto& j=*task(t.id);
        if (j.spec.kind==P || step==j.spec.step || !step || step>100000 ||
            (j.state!=State::pending && count(State::pending)+j.spec.background>=limit.pending))
            return false;
        ++j.ticket.version;
        j.spec.step=step;
        j.state=State::pending;
        refresh();
        return true;
    }
    bool cancel(Ticket t) {
        if (!match(t) || task(t.id)->state==State::completed) return false;
        task(t.id)->state=State::cancelled;
        refresh();
        return true;
    }
    Value compute(Spec s) {
        if (s.kind==P) return {P,compute(task(s.left)->spec).mc,compute(task(s.right)->spec).mrh};
        const int v=devices.at(s.kind==T?a:b).value;
        const int q=v-v%int(s.step);
        return s.kind==T ? Value{T,q,0} : Value{H,0,q};
    }
    std::optional<Work> start() {
        Entry* pick=nullptr;
        for (auto& [id,j]:jobs) {
            auto s=j.spec;
            if (j.state!=State::pending || !fits(s,true)) continue;
            if (s.kind==P && (!result(s.left) || !result(s.right))) continue;
            if (!pick || (pick->spec.background && !s.background)) pick=&j;
        }
        if (!pick) return {};
        pick->state=State::running;
        return Work{pick->ticket,compute(pick->spec)};
    }
    bool finish(Work w, bool success=true) {
        if (!match(w.ticket)) return false;
        auto& j=*task(w.ticket.id);
        if (j.state!=State::running) return false;
        auto v=compute(j.spec);
        if (success && (w.value.kind!=v.kind || w.value.mc!=v.mc || w.value.mrh!=v.mrh)) return false;
        j.state=success?State::completed:State::failed;
        refresh();
        return true;
    }
    std::optional<Value> result(Key id) {
        if (!task(id) || task(id)->state!=State::completed) return {};
        return compute(task(id)->spec);
    }
};

// Each implementation receives this same trace and independently checks the specified outcomes.
struct Report {
    std::string trace;
    unsigned peak_slots=0, peak_memory=0, final_used=0, samples=0;
    int weak_mc=0;
    Value pair{};
};
template<class G> Report exercise() {
    Report report;
    G g(71,{2,10,3,1,4});
    std::ostringstream log;
    auto record=[&] {
        log<<g.topology()<<'/'<<g.used_slots()<<'/'<<g.used_memory()<<' ';
        unsigned running=0, bytes=0;
        for (Key k=1;k<=16;++k) if (auto t=g.task(k)) {
            if (t->state==State::running) { ++running; bytes+=t->spec.memory; }
            log<<k<<'.'<<t->ticket.version<<'.'<<int(t->state);
            if (auto r=g.result(k)) log<<'='<<r->mc<<','<<r->mrh;
            log<<';';
        }
        ++report.samples;
        report.peak_slots=std::max(report.peak_slots,running);
        report.peak_memory=std::max(report.peak_memory,bytes);
        CHECK(running==g.used_slots() && bytes==g.used_memory() && bytes<=10 && running<=2);
    };
    auto launch=[&](Key expected) {
        auto w=g.start();
        CHECK(w && w->ticket.id==expected);
        record();
        return *w;
    };
    auto submit=[&](Spec s, Admit expected=Admit::ok) {
        CHECK(g.view() && g.submit(*g.view(),s)==expected);
        record();
    };
    CHECK(g.add(1,T) && g.add(2,H) && g.add(3,T) && !g.add(1,H));
    CHECK(g.ingest(1,1,Temp{1,0,21341},100) && g.ingest(2,1,Hum{1,0,56890},90));
    CHECK(!g.ingest(2,1,Temp{2,0,5},90) && !g.ingest(1,1,Temp{1,0,0},90));
    CHECK(!g.bind(0,2,1) && g.bind(0,1,2) && !g.bind(0,3,2));
    const auto initial=g.view().value();
    CHECK(initial.mc==21341 && initial.mrh==56890 && initial.until==90);
    submit({1,T,70,6,true,100});
    submit({1,T,70,6},Admit::duplicate);
    submit({2,H,70,4,false,1000});
    submit({3,P,80,2,false,1,2,1},Admit::invalid);
    submit({3,P,80,2,false,1,1,2});
    submit({4,H,80,1},Admit::full);
    auto h=launch(2); // foreground first
    CHECK(!g.start()); // pair blocked, background cannot spend reserve
    CHECK(g.finish(h));
    auto old=launch(1);
    CHECK(g.edit(old.ticket,1000) && !g.finish(old));
    CHECK(g.task(3)->state==State::obsolete && g.used_memory()==0);
    submit({4,P,80,2,false,1,1,2});
    auto t=launch(1);
    CHECK(!g.finish(old) && t.ticket.version==2);
    auto bad=t;
    bad.value.kind=H;
    CHECK(!g.finish(bad));
    bad=t;
    bad.value.mc++;
    CHECK(!g.finish(bad) && g.used_memory()==6 && g.finish(t) && !g.finish(t));
    auto pair=launch(4);
    CHECK(g.finish(pair) && !g.cancel(pair.ticket));
    report.pair=g.result(4).value();
    CHECK(g.result(4).value().mc==21000 && g.result(4)->mrh==56000);
    record();
    CHECK(g.ingest(3,1,Temp{1,0,21999},100) && g.result(4));
    CHECK(g.edit(t.ticket,10) && !g.result(4));
    submit({5,P,80,2,false,1,1,2});
    auto pending=launch(1);
    CHECK(g.bind(1,3,2) && !g.finish(pending) && !g.result(2));
    CHECK(g.task(5)->state==State::obsolete && g.used_memory()==0);
    CHECK(g.submit(initial,{6,T,60,2})==Admit::unavailable);
    CHECK(g.sample(1)->value==21341 && g.view()->mc==21999);
    submit({6,T,60,2});
    submit({7,H,60,3});
    submit({8,P,60,1,false,1,6,7});
    auto x=launch(6), y=launch(7);
    CHECK(g.finish(x,false) && g.task(8)->state==State::obsolete && !g.finish(x));
    CHECK(g.cancel(y.ticket) && !g.cancel(y.ticket) && !g.finish(y));
    CHECK(g.used_memory()==0);
    submit({9,T,20,6,true});
    auto pre=launch(9);
    submit({10,H,30,4});
    auto front=launch(10);
    CHECK(g.used_memory()==10 && g.advance(20) && !g.advance(19));
    CHECK(!g.finish(pre) && g.task(9)->state==State::expired && g.used_memory()==4);
    CHECK(g.connect(2,1,false) && !g.view() && !g.finish(front) && g.used_slots()==0);
    CHECK(g.sample(3) && !g.sample(2) && !g.connect(2,1,true));
    CHECK(g.connect(2,2,true) && !g.view());
    CHECK(!g.ingest(2,1,Hum{2,20,55000},80) && g.ingest(2,3,Hum{1,20,55000},80));
    auto restored=g.view().value();
    submit({11,H,90,2});
    auto fresh=launch(11);
    CHECK(g.ingest(2,3,Hum{2,21,58000},90)==false);
    CHECK(g.ingest(2,3,Hum{2,20,58000},90) && !g.finish(fresh));
    CHECK(g.submit(restored,{12,H,50,1})==Admit::unavailable);
    submit({12,H,99,1});
    CHECK(g.finish(launch(12)) && g.advance(90) && !g.view() && !g.result(12));
    CHECK(g.bind(g.topology(),0,0) && !g.view());
    CHECK(g.ingest(2,3,Hum{3,90,59000},120) && g.sample(2) && g.sample(3));
    CHECK(g.bind(g.topology(),1,2) && g.view()->mrh==59000);
    CHECK(g.submit(initial,{13,T,95,1})==Admit::unavailable);
    submit({13,T,99,7,true},Admit::fallback);
    submit({13,T,99,6,true});
    submit({14,H,99,2,true});
    submit({15,T,99,1,true},Admit::full);
    submit({15,T,99,4});
    CHECK(g.cancel(g.task(13)->ticket) && g.finish(launch(15)));
    auto last=launch(14);
    CHECK(g.bind(g.topology(),0,0) && !g.finish(last) && !g.used_memory());
    record();

    G weak(72,{1,2,1,1,2});
    CHECK(weak.add(1,T) && weak.add(2,H) && weak.bind(0,1,2));
    CHECK(weak.ingest(1,1,Temp{1,0,21341},100) && weak.ingest(2,1,Hum{1,0,56890},90));
    auto v=weak.view().value();
    CHECK(weak.submit(v,{1,T,9,1,true})==Admit::fallback);
    CHECK(weak.submit(v,{1,T,9,2})==Admit::ok);
    auto local=weak.start().value();
    auto other=local;
    other.ticket.session=71;
    CHECK(!weak.finish(other) && weak.finish(local) && !weak.used_memory());
    CHECK(weak.result(1)->mc==initial.mc);
    // Simultaneous direct deadlines should not depend on numeric parent order.
    G ties(73,{2,10,3});
    CHECK(ties.add(1,T) && ties.add(2,H) && ties.bind(0,1,2));
    CHECK(ties.ingest(1,1,Temp{1,0,20000},10) && ties.ingest(2,1,Hum{1,0,40000},10));
    auto snapshot=ties.view().value();
    CHECK(ties.submit(snapshot,{1,T,5,1})==Admit::ok);
    CHECK(ties.submit(snapshot,{2,H,6,1})==Admit::ok);
    CHECK(ties.submit(snapshot,{3,P,5,1,false,1,1,2})==Admit::ok);
    CHECK(ties.advance(5));
    CHECK(ties.task(3)->state==State::expired);
    report.weak_mc=weak.result(1)->mc;
    report.trace=log.str();
    report.final_used=g.used_memory();
    return report;
}
} // namespace

int main() {
    const auto reference=exercise<Registry>();
    const auto actual=exercise<Graph>();
    CHECK(reference.trace==actual.trace && reference.weak_mc==actual.weak_mc);
    std::cout<<"{\"same_trace\":true,\"snapshots\":"<<actual.samples
             <<",\"pair\":["<<actual.pair.mc<<','<<actual.pair.mrh<<"]"
             <<",\"peak_slots\":"<<actual.peak_slots<<",\"peak_memory_units\":"<<actual.peak_memory
             <<",\"final_used\":"<<actual.final_used<<",\"weak_foreground_mc\":"<<actual.weak_mc
             <<",\"graph_bytes\":"<<sizeof(Graph)<<"}\n";
}
