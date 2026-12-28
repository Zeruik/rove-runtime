// SPDX-License-Identifier: MIT
// Standalone executable only. Fail a chosen registration allocation.
#include <rove/runtime.hpp>
#include <cstdlib>
#include <new>
#include <iostream>
static int countdown = 0;
void* operator new(std::size_t n) {
    if (countdown && --countdown == 0) throw std::bad_alloc{};
    if (void* p=std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc{};
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p,std::size_t) noexcept { std::free(p); }

int main() {
    using namespace rove;
#ifndef ROVE_BASELINE
    Runtime setup;
    const std::string source="/w", route="/t";
    bool node_failed=false, topic_failed=false;
    countdown=1;
    try { setup.add_node(source); }
    catch(const std::bad_alloc&) {node_failed=true;}
    countdown=0;
    const auto nodes=setup.node_count();
    auto writer=setup.add_node(source);
    countdown=1;
    try { setup.advertise(writer,route); }
    catch(const std::bad_alloc&) {topic_failed=true;}
    countdown=0;
    const auto topics=setup.topic_count();
    auto route_id=setup.advertise(writer,route);
    std::cout<<"orphan_nodes="<<nodes<<" orphan_topics="<<topics<<"\n";
    if(!node_failed || !topic_failed || nodes || topics || writer || route_id ||
       setup.discover(source)!=writer || setup.topic(route_id).writer!=writer) return 4;
#endif
    Runtime g;
    auto w=g.add_node("/w"), r=g.add_node("/r");
    const std::string name="/t";
    auto t=g.advertise(w,name);
    g.transition(w,State::active);
    g.transition(r,State::active);
    bool failed=false;
    countdown=2;
    try { g.subscribe(r,name,2,Overflow::reject); }
    catch(const std::bad_alloc&) {failed=true;}
    countdown=0;
    auto ghosts=g.reader_count();
    if(!failed || !g.topic(t).readers.empty()) return 2;
    bool refused=false;
    try { g.subscribe(r,name,1,static_cast<Overflow>(2)); }
    catch(const std::invalid_argument&) {refused=true;}
    auto id=g.subscribe(r,name,2,Overflow::reject);
    if(g.publish(t,{1,1,20,0})!=Result::accepted ||
       g.publish(t,{2,2,21,0})!=Result::accepted) return 3;
    std::cout<<"orphan_readers="<<ghosts<<" invalid_refused="<<refused
             <<" retry_id="<<id<<" unintended_drops="<<(refused?0:g.inbox(id-1).metrics().dropped)<<"\n";
    return (ghosts || !refused || id || g.reader_count()!=1 || g.take(id)->sequence!=1) ? 1 : 0;
}
