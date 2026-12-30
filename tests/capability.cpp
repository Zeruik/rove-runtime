// SPDX-License-Identifier: MIT
#include <rove/capability.hpp>
#include <rove/composite.hpp>
#include <chrono>
#include <iostream>
#include <map>
#include <vector>

namespace {
using namespace rove::capability::v1;
using rove::State;
void check(bool ok, int line) {
    if (!ok) throw std::logic_error("capability check at line " + std::to_string(line));
}
#define CHECK(...) check((__VA_ARGS__), __LINE__)

Contract scalar(Unit u) {
    return {Function::read,1,2,1,{Shape::scalar,u,1},{Shape::scalar,u,1}};
}
Node room(Key id) {
    Node n{id,environment|teaching,portable|offline,Platform::linux,State::active,100,
           {2,96},{1,32}};
    n.offers[0] = Capability{7,scalar(Unit::milli_c),{1,64},5,true};
    n.offers[2] = Capability{2,scalar(Unit::milli_percent_rh),{1,32},3,true};
    return n;
}
Request query() {
    return {scalar(Unit::milli_c),environment|teaching,offline,Platform::any,{1,64},90};
}

// Independent registry: stage-by-stage relational filtering of well-formed records.
// The final ordered map picks the minimum rank without consulting Directory.
struct Ordinary {
    std::map<Key,Node> nodes;
    std::map<Key,Tick> revisions;
    Tick now = 0;
    using Row = std::pair<const Node*,const Capability*>;
    Match select(const Request& r) const {
        if (r.deadline_ns <= now) return {Reason::deadline,{}};
        std::vector<Row> rows;
        for (const auto& [id,n] : nodes)
            for (const auto& c : n.offers)
                if (c && c->api.function == r.api.function) rows.emplace_back(&n,&*c);
        if (rows.empty()) return {Reason::absent,{}};
        const auto retain = [&](auto predicate) {
            rows.erase(std::remove_if(rows.begin(),rows.end(),[&](Row p){
                return !predicate(*p.first,*p.second);
            }),rows.end());
            return !rows.empty();
        };
        if (!retain([&](auto& n,auto&){
            return !(r.domains & ~n.domains) && !(r.traits & ~n.traits) &&
                   (r.platform == n.platform || r.platform == Platform::any);
        })) return {Reason::labels,{}};
        if (!retain([&](auto&,auto& c){
            return c.api.adapter == r.api.adapter && c.api.major == r.api.major &&
                   r.api.minor <= c.api.minor;
        })) return {Reason::version,{}};
        auto port = [](Port p) { return std::make_tuple(p.schema,p.unit,p.shape); };
        if (!retain([&](auto&,auto& c){
            return port(r.api.input)==port(c.api.input) && port(r.api.output)==port(c.api.output);
        })) return {Reason::ports,{}};
        if (!retain([](auto&,auto& c){ return c.permitted; })) return {Reason::denied,{}};
        if (!retain([](auto& n,auto&){ return n.state==State::active; }))
            return {Reason::inactive,{}};
        if (!retain([&](auto& n,auto&){ return n.until_ns > now; }))
            return {Reason::expired,{}};
        if (!retain([&](auto& n,auto& c){
            return now+c.duration_ns < r.deadline_ns && now+c.duration_ns < n.until_ns;
        })) return {Reason::deadline,{}};
        if (!retain([&](auto& n,auto& c){
            return Tick(c.need.slots)+n.reserve.slots <= n.available.slots &&
                   Tick(c.need.kib)+n.reserve.kib <= n.available.kib &&
                   r.budget.slots >= c.need.slots && r.budget.kib >= c.need.kib;
        })) return {Reason::resources,{}};
        std::map<std::tuple<Tick,Key,Key>,Binding> ranks;
        for (auto [n,c] : rows)
            ranks[{c->duration_ns,n->id,c->id}] = {81,revisions.at(n->id),n->id,c->id};
        return {Reason::matched,ranks.begin()->second};
    }
};
const char* label(Reason reason) {
    constexpr const char* names[] = {"invalid","absent","labels","version","ports","denied",
                                     "inactive","expired","deadline","resources","matched"};
    return names[static_cast<unsigned>(reason)];
}
void compare() {
    Directory d(81);
    Ordinary ref;
    unsigned count=0;
    auto set = [&](Key id,std::optional<Node> n) {
        CHECK(d.replace(id,ref.revisions[id],n)==Change::ok);
        if (n) ref.nodes[id]=*n;
        else ref.nodes.erase(id);
        CHECK(d.revision(id)==++ref.revisions[id]);
    };
    auto probe = [&](const char* name,Request q,Reason expected,Key node=0,Key cap=0) {
        const auto a=d.select(q), b=ref.select(q);
        CHECK(a.reason==expected && b.reason==expected);
        CHECK(bool(a.binding)==bool(node) && bool(b.binding)==bool(node));
        if (node) {
            CHECK(d.eligible(*a.binding,q) && d.eligible(*b.binding,q));
            CHECK(a.binding->node==node && b.binding->node==node);
            CHECK(a.binding->capability==cap && b.binding->capability==cap);
        }
        ++count;
        std::cout<<"{\"case\":\""<<name<<"\",\"both\":\""<<label(expected)
                 <<"\",\"node\":"<<node<<",\"offer\":"<<cap<<",\"revision\":"
                 <<d.revision(node)<<"}\n";
        return a.binding;
    };
    const Request q=query();
    probe("empty",q,Reason::absent);
    Node n=room(2);
    set(2,n);
    auto first=*probe("two-labels",q,Reason::matched,2,7);
    Request r=q;
    r.api=scalar(Unit::milli_percent_rh);
    probe("second-offer",r,Reason::matched,2,2);
    r.api=scalar(Unit::fraction_rh);
    probe("no-unit-conversion",r,Reason::ports);
    r=q; ++r.api.input.schema; probe("input-schema",r,Reason::ports);
    r=q; ++r.api.output.schema; probe("output-schema",r,Reason::ports);
    r=q; ++r.api.major; probe("major",r,Reason::version);
    r=q; ++r.api.minor; probe("minor-too-new",r,Reason::version);
    r=q; --r.api.minor; probe("older-minor",r,Reason::matched,2,7);
    r=q; ++r.api.adapter; probe("adapter",r,Reason::version);
    r=q; r.traits|=low_power; probe("missing-trait",r,Reason::labels);
    r=q; r.platform=Platform::windows; probe("platform",r,Reason::labels);
    r=q; r.api.function=Function::mean; r.api.input.shape=Shape::series;
    probe("no-mean",r,Reason::absent);
    n.domains|=statistics;
    n.offers[1]=Capability{1,r.api,{1,64},6,true};
    set(2,n);
    CHECK(!d.eligible(first,q));
    r.domains|=statistics;
    auto mean=*probe("added-mean",r,Reason::matched,2,1);
    n.offers[1].reset();
    set(2,n);
    CHECK(!d.eligible(mean,r));
    probe("withdraw-mean",r,Reason::absent);
    n.offers[0]->permitted=false;
    set(2,n); probe("not-permitted",q,Reason::denied);
    n.offers[0]->permitted=true;
    n.state=State::paused;
    set(2,n); probe("paused",q,Reason::inactive);
    n.state=State::active;
    n.available.kib=95;
    set(2,n); probe("one-kib-short",q,Reason::resources);
    n.available.kib=96;
    n.available.slots=1;
    set(2,n); probe("reserve-only",q,Reason::resources);
    n.available.slots=2;
    set(2,n);
    r=q; r.budget.kib=63; probe("client-limit",r,Reason::resources);
    r=q; r.deadline_ns=5; probe("finish-at-deadline",r,Reason::deadline);
    r.deadline_ns=6; probe("one-tick-spare",r,Reason::matched,2,7);
    Node a=room(1);
    a.offers[1]=a.offers[0];
    a.offers[1]->id=3;
    set(1,a);
    auto tied=*probe("rank-by-id",q,Reason::matched,1,3);
    std::swap(a.offers[0],a.offers[1]);
    set(1,a); probe("order-independent",q,Reason::matched,1,3);
    CHECK(!d.eligible(tied,q));
    n.offers[0]->duration_ns=4;
    set(2,n);
    auto fast=*probe("shorter-declaration",q,Reason::matched,2,7);
    set(2,{});
    CHECK(!d.eligible(fast,q) && !d.describe(2));
    probe("fallback-selection",q,Reason::matched,1,3);
    CHECK(d.replace(2,fast.revision,n)==Change::stale);
    set(2,n);
    CHECK(!d.eligible(fast,q));
    auto current=*probe("same-id-new-revision",q,Reason::matched,2,7);
    Directory other(82);
    for (Tick i=0;i<current.revision;++i) CHECK(other.replace(2,i,n)==Change::ok);
    CHECK(!other.eligible(current,q));
    auto bad=n;
    bad.offers[1]=bad.offers[0];
    CHECK(d.replace(2,current.revision,bad)==Change::invalid);
    bad=n; bad.reserve.kib=97;
    CHECK(d.replace(2,current.revision,bad)==Change::invalid);
    CHECK(d.eligible(current,q));
    r=q; r.api.input.unit=Unit::celsius;
    CHECK(d.select(r).reason==Reason::invalid && !d.eligible(current,r));
    r=q; r.domains=8;
    CHECK(d.select(r).reason==Reason::invalid && d.replace(9,0,n)==Change::invalid);
    set(1,{});
    CHECK(d.eligible(current,q));
    CHECK(d.advance(90) && !d.advance(89) && !d.eligible(current,q));
    ref.now=90;
    probe("expired-request",q,Reason::deadline);
    r=q; r.deadline_ns=120;
    CHECK(d.advance(96)); ref.now=96; probe("finish-at-lease",r,Reason::deadline);
    CHECK(d.advance(100)); ref.now=100; probe("expired-node",r,Reason::expired);
    CHECK(!d.advance(rove::max_time+1));
    std::cout<<"{\"compared\":"<<count<<",\"node_bytes\":"<<sizeof(Node)
             <<",\"directory_bytes\":"<<sizeof(Directory)<<"}\n";
}

// A caller-side boundary. Revoking a declaration does not mutate Graph.
void consume() {
    namespace cv = rove::composite::v1;
    cv::Graph g(90,{2,10,3});
    CHECK(g.add(1,cv::Kind::temperature) && g.add(2,cv::Kind::humidity));
    CHECK(g.ingest(1,1,rove::graph::v1::Scalar<1>{1,0,21341},100));
    CHECK(g.ingest(2,1,rove::graph::v1::Scalar<2>{1,0,56890},90));
    CHECK(g.bind(0,1,2));
    Directory d(81);
    auto t=room(1), h=room(2);
    t.offers[2].reset();
    h.offers[0].reset();
    CHECK(d.replace(1,0,t)==Change::ok && d.replace(2,0,h)==Change::ok);
    auto qt=query(), qh=qt;
    qh.api=scalar(Unit::milli_percent_rh);
    auto bt=d.select(qt).binding.value(), bh=d.select(qh).binding.value();
    const auto v=g.view().value();
    auto usable=[&] {
        auto live=g.view();
        return d.eligible(bt,qt) && d.eligible(bh,qh) && live &&
               v.temperature==bt.node && v.humidity==bh.node &&
               v.session==live->session && v.epoch==live->epoch && v.revision==live->revision;
    };
    CHECK(usable() && v.mc==21341 && v.mrh==56890);
    CHECK(d.replace(1,1,{})==Change::ok && !usable());
    CHECK(g.view()->revision==v.revision && g.sample(1)->value==21341);
    CHECK(d.replace(1,2,t)==Change::ok && !usable());
    bt=d.select(qt).binding.value();
    CHECK(usable());
    CHECK(g.ingest(1,1,rove::graph::v1::Scalar<1>{2,0,21500},100));
    CHECK(d.eligible(bt,qt) && !usable());
    std::cout<<"{\"view\":["<<v.mc<<','<<v.mrh
             <<"],\"withdrawal_blocked\":true,\"old_view_blocked\":true,\"ordinary_mc\":"
             <<g.sample(1)->value<<"}\n";
}

// Timing only: compact flat registry for valid, live, prechecked room requests at tick 0.
// Both variants have identical inputs and one or more eligible offers on every call.
using Fleet=std::array<Node,8>;
template<bool classify>
unsigned flat(const Fleet& fleet,const Request& q) {
    Tick best=rove::max_time;
    unsigned key=0;
    for (const auto& n:fleet) {
        if constexpr (classify) {
            if ((q.domains & n.domains)!=q.domains || (q.traits & n.traits)!=q.traits ||
                (q.platform!=Platform::any && n.platform!=q.platform)) continue;
        }
        if (n.state!=State::active) continue;
        for (const auto& x:n.offers) if (x) {
            const auto& a=x->api;
            if (!x->permitted || a.function!=q.api.function || a.major!=q.api.major ||
                a.minor<q.api.minor || a.adapter!=q.api.adapter ||
                a.input.shape!=q.api.input.shape || a.output.shape!=q.api.output.shape ||
                a.input.unit!=q.api.input.unit || a.output.unit!=q.api.output.unit ||
                a.input.schema!=q.api.input.schema || a.output.schema!=q.api.output.schema ||
                x->duration_ns>=n.until_ns || x->duration_ns>=q.deadline_ns ||
                x->need.slots>q.budget.slots || x->need.kib>q.budget.kib ||
                x->need.kib>n.available.kib-n.reserve.kib ||
                x->need.slots>n.available.slots-n.reserve.slots) continue;
            unsigned candidate=16*n.id+x->id; // fixture IDs < 16
            if (x->duration_ns<best || (x->duration_ns==best && candidate<key)) {
                key=candidate;
                best=x->duration_ns;
            }
        }
    }
    return key;
}
void cost() {
    Fleet fleet{};
    Directory d(101);
    for (unsigned i=0;i<8;++i) {
        auto& n=fleet[i];
        n=room(i+1);
        n.offers[0]->duration_ns=9-i;
        n.offers[2]->duration_ns=2+i;
        CHECK(d.replace(n.id,0,n)==Change::ok);
    }
    std::array<Request,64> queries{};
    for (unsigned i=0;i<queries.size();++i) {
        auto& q=queries[i];
        q=query();
        if (i&1) q.api=scalar(Unit::milli_percent_rh);
        if (i&2) q.domains=environment;
        if (i&4) q.traits|=portable;
        if (i&8) q.platform=Platform::linux;
        if (i&16) --q.api.minor;
        if (i&32) q.deadline_ns=6;
    }
    auto lookup=[&](const Request& q){
        const auto b=d.select(q).binding.value();
        return 16*b.node+b.capability;
    };
    unsigned sum=0;
    for (const auto& q:queries) {
        auto key=lookup(q);
        CHECK(key && key==flat<true>(fleet,q) && key==flat<false>(fleet,q));
        sum+=key;
    }
    auto measure=[&](auto f,const char* name,int round) {
        constexpr unsigned calls=32768;
        unsigned checksum=0;
        auto start=std::chrono::steady_clock::now();
        for (unsigned i=0;i<calls;++i) checksum+=f(queries[i%queries.size()]);
        auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now()-start).count();
        CHECK(checksum==sum*(calls/queries.size()));
        std::cout<<"{\"round\":"<<round<<",\"mode\":\""<<name<<"\",\"calls\":"<<calls
                 <<",\"ns\":"<<ns<<",\"checksum\":"<<checksum<<"}\n";
    };
    for (int round=0;round<6;++round)
        for (int j=0;j<3;++j)
            switch ((round+j)%3) {
            case 0: measure([&](auto& q){return flat<false>(fleet,q);},"flat_skip",round); break;
            case 1: measure([&](auto& q){return flat<true>(fleet,q);},"flat_labels",round); break;
            case 2: measure(lookup,"directory",round); break;
            }
}
} // namespace
int main() {
    compare();
    consume();
    cost();
}
