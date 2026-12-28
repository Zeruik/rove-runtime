// SPDX-License-Identifier: MIT
#include <rove/runtime.hpp>
#include <iostream>
using namespace rove;
static void require(bool ok) { if(!ok) throw std::logic_error("resume invariant"); }

template<class Graph> void run(const char* storage, bool discard) {
    Graph graph;
    const Id w=graph.add_node("/lab/source"), fast=graph.add_node("/lab/archive"),
             slow=graph.add_node("/lab/display");
    const Id t=graph.advertise(w,"/temperature");
    auto archive=graph.subscribe(fast,"/temperature",1,Overflow::reject);
#ifdef ROVE_BASELINE
    auto display=graph.subscribe(slow,"/temperature",8,Overflow::reject);
#else
    auto display=graph.subscribe_display(slow,"/temperature",8,Overflow::reject);
#endif
    for(auto id:{w,fast,slow}) graph.transition(id,State::active);
    constexpr unsigned cycles=4096;
    SamplingJob job(20*cycles);
    auto send=[&](const Temperature& sample) {
        require(graph.publish(t,sample)==Result::accepted);
        auto copy=graph.take(archive);
        require(copy && copy->sequence==sample.sequence && copy->stamp_ns==sample.stamp_ns &&
                copy->celsius==sample.celsius && copy->variance==sample.variance);
    };
    for(unsigned cycle=0;cycle<cycles;++cycle) {
        for(int i=0;i<8;++i) send(job.step(100));
        graph.transition(slow,State::paused);
        for(int i=0;i<11;++i) send(job.step(100));
        require(!graph.take(display) && graph.inbox(display).queued()==8);
#ifndef ROVE_BASELINE
        if(discard) {
            require(graph.discard_paused(display)==8);
            require(graph.discard_paused(display)==0);
        }
#endif
        graph.transition(slow,State::active);
        auto current=job.step(100);
        if(!discard) {
            require(graph.publish(t,current)==Result::full);
            require(!graph.take(archive) && graph.topic(t).last==current.sequence-1);
            for(unsigned i=1;i<=8;++i) {
                auto retained=graph.take(display);
                require(retained && retained->sequence==20*cycle+i);
            }
        }
        send(current);
        auto shown=graph.take(display);
        require(shown && shown->sequence==current.sequence && !graph.next().sample);
    }
    auto& a=graph.inbox(archive).metrics();
    auto& b=graph.inbox(display).metrics();
    require(job.state()==JobState::completed && graph.topic(t).gaps==0 &&
            a.delivered==cycles*20 && !a.dropped && a.high_water==1 &&
            b.high_water==8 && b.enqueued==cycles*9 && b.delivered+b.dropped==b.enqueued &&
            b.rejected==(discard?0:cycles) && b.rejected==graph.topic(t).rejected);
    std::cout<<storage<<" "<<(discard?"discard":"retain")<<" archive="<<a.delivered
             <<" display="<<b.delivered<<" discarded="<<b.dropped<<" retries="<<b.rejected<<"\n";
}
int main() {
    run<Runtime>("shared",false);
    run<InlineRuntime>("inline",false);
#ifndef ROVE_BASELINE
    run<Runtime>("shared",true);
    run<InlineRuntime>("inline",true);
#endif
}
