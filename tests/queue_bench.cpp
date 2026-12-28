// SPDX-License-Identifier: MIT
// Standalone measurement, intentionally outside the shipped runtime.
// Compile a second executable with ROVE_QUEUE_ALLOCATIONS for the census.
// The timed executable never replaces the allocator.
#include <rove/runtime.hpp>
#include "../src/platform.hpp"
#include <array>
#include <charconv>
#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <new>
#include <string_view>
#include <vector>

#ifdef ROVE_QUEUE_ALLOCATIONS
namespace census {
bool measuring = false;
std::uint64_t calls = 0, requested = 0;
}
#if defined(__GNUC__)
__attribute__((noinline))
#endif
void* operator new(std::size_t bytes) {
    if (void* memory = std::malloc(bytes ? bytes : 1)) {
        if (census::measuring) { ++census::calls; census::requested += bytes; }
        return memory;
    }
    throw std::bad_alloc();
}
#if defined(__GNUC__)
__attribute__((noinline))
#endif
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { ::operator delete(p); }
#endif

namespace {
using namespace rove;
using Timer = std::chrono::steady_clock;
constexpr std::size_t burst = 16;
constexpr std::size_t buckets = 1u<<20;
constexpr std::size_t overflow = buckets-1;
constexpr std::size_t pressure_rounds = 23;
static_assert(Timer::is_steady);
static_assert(sizeof(Temperature)==32);

void check(bool ok, const char* context) {
    if (!ok) throw std::runtime_error(context);
}
std::size_t number(std::string_view word) {
    std::size_t value=0;
    const auto end = word.data()+word.size();
    const auto result = std::from_chars(word.data(),end,value);
    check(result.ec==std::errc{} && result.ptr==end,"expected number");
    return value;
}

Temperature make_value(std::uint64_t seq) {
    return {seq,seq*1000000,20.0 + static_cast<double>(seq%64)/16.0,0.0625};
}
template<class Graph>
struct Fixture {
    Graph graph;
    Id route;
    explicit Fixture(std::size_t readers, std::size_t depth, Overflow policy) {
        const auto source=graph.add_node("/queue/probe");
        graph.transition(source,State::active);
        route=graph.advertise(source,"/queue/temperature");
        for (std::size_t i=0;i<readers;++i) {
            const auto node=graph.add_node("/queue/sink_"+std::to_string(i));
            graph.transition(node,State::active);
            check(graph.subscribe(node,"/queue/temperature",depth,policy)==i,"reader ID");
        }
    }
};

template<class D>
void validate(const D& d, std::uint64_t expected, std::size_t reader) {
    check(d.reader==reader && d.sample && d.sample->sequence==expected &&
          d.sample->stamp_ns==expected*1000000 && d.sample->variance==0.0625 &&
          d.sample->celsius==20.0+static_cast<double>(expected%64)/16.0,"payload or order");
}

// Same visitor for both APIs. Each callback receives its own observation timestamp.
// Release consumed slots immediately rather than keeping references in the buffer.
template<bool Batch,class Graph,class Visitor>
void consume(Graph& g,std::size_t count,std::array<typename Graph::Delivery,burst>& out,
             Visitor&& visit) {
    if constexpr(Batch) {
        for (std::size_t i=0;i<count;) {
            const auto got=g.next_batch(out);
            check(got==std::min(count-i,burst),"batch size");
            for (std::size_t j=0;j<got;++j) {
                visit(out[j],i++);
                out[j].sample.reset();
            }
        }
    } else {
        for (std::size_t i=0;i<count;++i) {
            auto d=g.next();
            visit(d,i);
        }
    }
}

// Analytic oracle, outside the timing process. Five of each 17 publications
// remain in a reader. Reject retains the first five. Latest retains the last five.
template<class Graph,bool Batch>
std::uint64_t pressure(std::size_t readers, Overflow policy) {
    constexpr std::size_t width=17, depth=5;
    Fixture<Graph> f(readers,depth,policy);
    std::array<typename Graph::Delivery,burst> out{};
    const bool reject=policy==Overflow::reject;
    std::uint64_t signature=0;
    for (std::size_t r=0;r<pressure_rounds;++r) {
        const auto base=r*width;
        for (std::size_t j=0;j<width;++j) {
            auto src=make_value(base+j+1);
            const auto result=f.graph.publish(f.route,src);
            src.celsius=-1000.0;
            check(result==(reject && j>=depth ? Result::full : Result::accepted),"overflow result");
        }
        consume<Batch>(f.graph,depth*readers,out,[&](const auto& d,std::size_t i) {
            const auto seq=base+(reject ? 1 : width-depth+1)+i/readers;
            validate(d,seq,i%readers);
            signature+=d.sample->sequence*(d.reader+1);
        });
        check(!f.graph.next().sample && f.graph.next_batch(out)==0,"pressure drain");
    }
    const auto lost=(width-depth)*pressure_rounds;
    const auto& t=f.graph.topic(f.route);
    check(t.accepted==(reject ? depth : width)*pressure_rounds &&
          t.rejected==(reject ? lost : 0) &&
          t.gaps==(reject ? (width-depth)*(pressure_rounds-1) : 0),"topic pressure");
    for (std::size_t i=0;i<readers;++i) {
        const auto& q=f.graph.inbox(i);
        const auto& m=q.metrics();
        check(q.queued()==0 && m.high_water==depth && m.enqueued==t.accepted &&
              m.delivered==depth*pressure_rounds && m.rejected==(reject ? lost : 0) &&
              m.dropped==(reject ? 0 : lost),"reader pressure");
    }
    return signature;
}

[[maybe_unused]] std::uint64_t rank_ns(const std::vector<std::uint32_t>& hist,std::uint64_t count,unsigned pct) {
    const auto rank=(count*pct+99)/100;
    std::uint64_t cumulative=0;
    for (std::size_t i=0;i<overflow;++i) {
        cumulative+=hist[i];
        if (cumulative>=rank) return i;
    }
    throw std::runtime_error("quantile outside exact histogram");
}

template<class Graph,bool Batch>
void trial(std::size_t readers, std::size_t n, std::size_t warmup) {
    constexpr bool shared=std::is_same_v<Graph,Runtime>;
    Fixture<Graph> f(readers,burst,Overflow::reject);
    std::array<typename Graph::Delivery,burst> out{};
    std::array<Timer::time_point,burst> started{};
    // Fixed 4 MiB for every process, independent of trial length and fan-out.
    std::vector<std::uint32_t> hist(buckets,0);
    std::uint64_t signature=0,maximum=0;
    auto cycle=[&](std::size_t base) {
        for (std::size_t i=0;i<burst;++i) {
            const auto src=make_value(base+i+1);
            started[i]=Timer::now();
            check(f.graph.publish(f.route,src)==Result::accepted,"unexpected rejection");
        }
        consume<Batch>(f.graph,burst*readers,out,[&](const auto& d,std::size_t i) {
            const auto end=Timer::now();
            const auto index=i/readers;
            validate(d,base+index+1,i%readers);
            const auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(end-started[index]).count();
            check(ns>=0,"timer");
            const auto duration=static_cast<std::uint64_t>(ns);
            ++hist[std::min<std::uint64_t>(overflow,duration)];
            maximum=std::max(maximum,duration);
            signature+=d.sample->sequence*(d.reader+1);
        });
    };

    for (std::size_t base=0;base<warmup;base+=burst) cycle(base);
    // Touch all bins, then reset. Both storage policies see the same instrumentation.
    std::fill(hist.begin(),hist.end(),0);
    maximum=signature=0;
#ifdef ROVE_QUEUE_ALLOCATIONS
    census::measuring=true;
#else
    const auto cpu0=platform::cpu_seconds();
    const auto begin=Timer::now();
#endif
    for (std::size_t base=warmup;base<warmup+n;base+=burst) cycle(base);
#ifdef ROVE_QUEUE_ALLOCATIONS
    census::measuring=false;
#else
    const auto end=Timer::now();
    const auto cpu=platform::cpu_seconds()-cpu0;
    const auto peak=platform::peak_bytes();
    const auto wall_ns=std::chrono::duration_cast<std::chrono::nanoseconds>(end-begin).count();
    check(wall_ns>0 && cpu>=0 && peak>0,"resource counters");
    const double wall=static_cast<double>(wall_ns)/1e9;
#endif
    const auto& topic=f.graph.topic(f.route);
    check(topic.accepted==warmup+n && topic.gaps==0 && topic.rejected==0,"topic totals");
    std::uint64_t received=0, dropped=0,inspected=0;
    for (std::size_t i=0;i<readers;++i) {
        const auto& q=f.graph.inbox(i);
        const auto& m=q.metrics();
        check(!q.queued() && m.delivered==n+warmup && m.enqueued==m.delivered &&
              m.high_water==burst && m.dropped==0 && m.rejected==0,"reader totals");
        received+=m.delivered-warmup;
        dropped+=m.dropped;
    }
    for (const auto v:hist) inspected+=v;
    check(inspected==received && received==n*readers && !f.graph.next().sample,"useful deliveries");
    const auto expected=std::uint64_t(n)*(2*warmup+n+1)/2*(readers*(readers+1)/2);
    check(signature==expected,"sequence sum");

    std::cout << std::setprecision(15)
              << "{\"version\":\"" << version << "\",\"storage\":\"" << (shared ? "shared" : "inline")
              << "\",\"api\":\"" << (Batch ? "batch16" : "next")
              << "\",\"readers\":" << readers << ",\"burst\":" << burst << ",\"depth\":" << burst
              << ",\"warmup\":" << warmup << ",\"published\":" << n
              << ",\"delivered\":" << received << ",\"dropped\":" << dropped
              << ",\"rejected\":" << topic.rejected << ",\"order_sum\":" << signature
              << ",\"payload_bytes\":" << sizeof(Temperature) << ",\"slot_bytes\":" << sizeof(typename Graph::Sample)
              << ",\"ring_bytes\":" << burst*readers*sizeof(typename Graph::Sample)
              << ",\"delivery_bytes\":" << sizeof(typename Graph::Delivery);
#if defined(__GNUC__)
    std::cout << ",\"compiler\":\"gcc-" << __GNUC__ << "." << __GNUC_MINOR__ << "." << __GNUC_PATCHLEVEL__ << "\"";
#elif defined(_MSC_VER)
    std::cout << ",\"compiler\":\"msvc-" << _MSC_VER << "\"";
#endif
#ifdef ROVE_QUEUE_ALLOCATIONS
    const auto latest=pressure<Graph,Batch>(readers,Overflow::latest);
    const auto reject=pressure<Graph,Batch>(readers,Overflow::reject);
    std::cout << ",\"kind\":\"census\",\"scalar_new_calls\":" << census::calls
              << ",\"scalar_new_bytes\":" << census::requested
              << ",\"pressure_rounds\":" << pressure_rounds
              << ",\"pressure_latest_sum\":" << latest
              << ",\"pressure_reject_sum\":" << reject;
#else
    std::cout << ",\"kind\":\"timing\",\"wall_ns\":" << wall_ns << ",\"cpu_s\":" << cpu
              << ",\"cpu_one_core_pct\":" << (100.0*cpu/wall) << ",\"peak_bytes\":" << peak
              << ",\"publications_s\":" << (static_cast<double>(n)/wall)
              << ",\"deliveries_s\":" << (static_cast<double>(received)/wall)
              << ",\"histogram_bytes\":" << hist.size()*sizeof(hist.front())
              << ",\"overflow_count\":" << hist[overflow] << ",\"max_ns\":" << maximum
              << ",\"p50_ns\":" << rank_ns(hist,received,50)
              << ",\"p95_ns\":" << rank_ns(hist,received,95)
              << ",\"p99_ns\":" << rank_ns(hist,received,99);
#endif
    std::cout << "}\n";
}

template<class Graph>
void run(bool batch,std::size_t readers,std::size_t n,std::size_t warmup) {
    if (batch) trial<Graph,true>(readers,n,warmup);
    else trial<Graph,false>(readers,n,warmup);
}
} // namespace

int main(int argc,char** argv) {
    try {
        check(argc==6,"usage: queue-bench shared|inline 1|4 next|batch16 publications warmup");
        const std::string_view storage=argv[1], method=argv[3];
        const auto readers=number(argv[2]), count=number(argv[4]), warmup=number(argv[5]);
        check(storage=="shared" || storage=="inline","storage");
        check(method=="next" || method=="batch16","api");
        check(readers==1 || readers==4,"readers");
        check(count && count<=8388608 && warmup<=1048576 && count%burst==0 &&
              warmup>=burst && warmup%burst==0,"burst-aligned counts");
        if (storage=="shared") run<rove::Runtime>(method=="batch16",readers,count,warmup);
        else run<rove::InlineRuntime>(method=="batch16",readers,count,warmup);
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "queue-bench: " << e.what() << '\n';
        return 2;
    }
}
