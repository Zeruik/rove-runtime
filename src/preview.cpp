// SPDX-License-Identifier: MIT
// Isolated synthetic study. No file, network, middleware or device inputs.
#include <rove/prediction.hpp>
#include "platform.hpp"
#include <charconv>
#include <chrono>
#include <csignal>
#include <iomanip>
#include <iostream>

namespace {
using namespace rove;
using namespace rove::preview;
using Clock = std::chrono::steady_clock;
volatile std::sig_atomic_t stop = 0;
extern "C" void interrupt(int) { stop = 1; }
constexpr Ns ms = 1000000;
constexpr Ns step = 100*ms;
constexpr Ns warm = 4096;
constexpr auto about = "Rove Runtime preview | TechABJ <zeruik@qq.com>";
enum class Scene { periodic, shift, mismatch, irregular, loss, burst, late, fast, slow, veto };
const std::map<std::string,Scene> scenes{
    {"periodic",Scene::periodic},{"step",Scene::shift},{"mismatch",Scene::mismatch},
    {"irregular",Scene::irregular},{"loss",Scene::loss},{"burst",Scene::burst},
    {"late",Scene::late},{"fast",Scene::fast},{"slow",Scene::slow},{"veto",Scene::veto}};
const std::map<std::string,Model> models{
    {"hold",Model::disabled},{"trend",Model::trend},{"seasonal",Model::seasonal}};
struct Options {
    std::string model = "hold", scene = "periodic";
    Ns count = 600;
    bool trace = false;
};
Options options(int argc, char** argv) {
    Options o;
    bool m = false, s = false, c = false;
    for (int i=1; i<argc; ++i) {
        const std::string key = argv[i];
        if (key == "--trace" && !o.trace) { o.trace = true; continue; }
        if (++i == argc) throw std::invalid_argument("missing_value");
        const std::string value = argv[i];
        if (key == "--model" && !m && models.count(value)) { o.model = value; m = true; }
        else if (key == "--scene" && !s && scenes.count(value)) { o.scene = value; s = true; }
        else if (key == "--count" && !c) {
            const auto end = value.data()+value.size();
            const auto n = std::from_chars(value.data(),end,o.count);
            if (n.ec != std::errc{} || n.ptr != end || o.count < 2 || o.count > 500000)
                throw std::invalid_argument("count");
            c = true;
        } else throw std::invalid_argument("unknown_value_or_duplicate");
    }
    if (o.trace && o.count > 4096) throw std::invalid_argument("trace_limit");
    return o;
}

Temperature fixture(Scene s, Ns i) {
    const Ns cycle = s == Scene::mismatch ? 36 : 40;
    const Ns phase = (i-1)%cycle;
    double value = 20.0 + double(std::min(phase,cycle-phase))/5.0;
    if (s == Scene::shift && (i/137)%2) value += 3.5;
    if (s == Scene::irregular) value += (double((i*73 + i*i*17)%97)-48.0)/60.0;
    return {i,i*step,value,0.01};
}
bool lost(Scene s, Ns i) {
    return (s == Scene::loss && i%71 == 0) ||
           (s == Scene::burst && i%127 >= 119);
}
Time local_time(Scene s, Ns t) {
    if (s == Scene::fast) return {t+15*ms,15*ms};
    if (s == Scene::slow) return {t-15*ms,15*ms};
    return {t,ms};
}

struct Path {
    Runtime graph;
    Id topic{};
    Path() {
        auto a = graph.add_node("/lab/source"), b = graph.add_node("/lab/dashboard");
        topic = graph.advertise(a,"/lab/temperature");
        graph.subscribe(b,"/lab/temperature",1,Overflow::latest);
        graph.transition(a,State::active);
        graph.transition(b,State::active);
    }
};
struct Extension {
    Display display;
    PredictionGraph hints;
    Id topic{};
    explicit Extension(Policy policy) : display(policy) {
        auto a = hints.add_node("/preview/model"), b = hints.add_node("/preview/display");
        topic = hints.advertise(a,"/preview/temperature");
        hints.subscribe(b,"/preview/temperature",1,Overflow::latest);
        hints.transition(a,State::active);
        hints.transition(b,State::active);
    }
    void relay(const Prediction& p) {
        if (hints.publish(topic,p) != Result::accepted) throw std::logic_error("hint_graph");
        auto item = hints.next();
        if (!item.sample || item.sample->target_sequence != p.target_sequence ||
            item.sample->source_sequence != p.source_sequence ||
            item.sample->estimate_c != p.estimate_c) throw std::logic_error("hint_mismatch");
    }
};

struct Series {
    std::vector<double> values;
    std::size_t n = 0;
    double sum = 0, squares = 0;
    explicit Series(std::size_t count):values(count) {}
    void add(double x) {
        values.at(n++) = x;
        sum += x;
        squares += x*x;
    }
    double mean() const { return n ? sum/double(n) : 0; }
    void order() { std::sort(values.begin(),values.begin()+static_cast<std::ptrdiff_t>(n)); }
    double pct(std::size_t p) const { return n ? values[(n*p+99)/100-1] : 0; }
    void percentiles(const char* name) {
        order();
        std::cout << ",\"" << name << "\":[" << pct(50) << ',' << pct(95) << ',' << pct(99) << ']';
    }
};
struct Results {
    Ns delivered=0, issued=0, used=0, expired=0, matched=0, exceeded=0, invalidated=0;
    Ns in_scale=0, encoded=0, received=0, rejected_clock=0, muted=0, unresolved=0;
    Ns last_id=0, last_stamp=0;
    Series errors, estimates, native, enhanced, delays;
    explicit Results(std::size_t n):errors(n),estimates(n),native(n),enhanced(n),delays(n) {}
    void resolve(const Correction& c) {
        if (c.residual_c) {
            ++matched;
            if (c.reason == Why::exceeded) ++exceeded;
        } else if (c.reason == Why::expired) ++expired;
        else ++invalidated;
    }
};
void frame(Ns i, const std::optional<Prediction>& p, const std::optional<Correction>& c,
           const std::optional<Temperature>& observation, const std::optional<Temperature>& held,
           const Temperature& oracle, Ns delay) {
    std::cout << "{\"event\":\"display\",\"target\":" << i << ",\"target_ns\":" << i*step
              << ",\"oracle_c\":" << oracle.celsius << ",\"prior_c\":";
    if (held) std::cout << held->celsius;
    else std::cout << "null";
    std::cout << ",\"observation\":";
    if (observation)
        std::cout << "{\"sequence\":" << observation->sequence << ",\"stamp_ns\":" << observation->stamp_ns
                  << ",\"subscriber_visible_ns\":" << observation->stamp_ns + delay
                  << ",\"value_c\":" << observation->celsius << ",\"delay_ns\":" << delay << '}';
    else std::cout << "null";
    std::cout << ",\"prediction\":";
    if (p) {
        std::cout << "{\"version\":" << p->version << ",\"model\":" << unsigned(p->model)
                  << ",\"revision\":" << p->revision << ",\"session\":" << p->session
                  << ",\"source_sequence\":" << p->source_sequence << ",\"source_ns\":" << p->source_ns
                  << ",\"source_visible_ns\":" << p->source_visible_ns
                  << ",\"subscriber_visible_ns\":" << p->subscriber_visible_ns
                  << ",\"issued_ns\":" << p->issued_ns << ",\"target_sequence\":" << p->target_sequence
                  << ",\"target_ns\":" << p->target_ns << ",\"expires_ns\":" << p->expires_ns
                  << ",\"estimate_c\":" << p->estimate_c << ",\"uncertainty_c\":" << p->uncertainty_c << '}';
    } else std::cout << "null";
    std::cout << ",\"resolution\":";
    if (c) {
        std::cout << "{\"source_sequence\":" << c->prior.source_sequence
                  << ",\"target_sequence\":" << c->prior.target_sequence
                  << ",\"observed_sequence\":" << c->observed_sequence
                  << ",\"reason\":\"" << (c->reason == Why::expired ? "expired" :
                      c->reason == Why::exceeded ? "exceeded" :
                      c->reason == Why::matched ? "matched" : "invalidated") << "\",\"residual_c\":";
        if (c->residual_c) std::cout << *c->residual_c;
        else std::cout << "null";
        std::cout << '}';
    } else std::cout << "null";
    std::cout << "}\n";
}

void exercise(const Options& opt, Ns n, bool measure) {
    const auto scene = scenes.at(opt.scene);
    Policy policy;
    policy.model = models.at(opt.model);
    if (scene == Scene::veto) policy.max_uncertainty = 0.05;
    Path path;
    std::optional<Extension> extension;
    if (policy.model != Model::disabled) extension.emplace(policy);
    Results r{static_cast<std::size_t>(n)};
    std::optional<Temperature> held;
    const auto cpu = platform::cpu_seconds();
    const auto begin = Clock::now();
    for (Ns i=1; i<=n; ++i) {
        if (stop) return;
        // The estimate is selected before the evaluator creates the current oracle.
        std::optional<Prediction> p;
        if (extension) p = extension->display.at(i,local_time(scene,i*step+5*ms));
        const auto truth = fixture(scene,i);
        const auto data = wire::encode(wire::Kind::temperature,truth);
        r.encoded += data.size();
        if (held) {
            const auto error = std::abs((p ? p->estimate_c : held->celsius) - truth.celsius);
            r.errors.add(error);
            if (p) {
                ++r.used;
                r.estimates.add(error);
                if (error <= p->uncertainty_c) ++r.in_scale;
            }
        }
        const Ns delay = (scene == Scene::late ? 65 : (18 + (i*37)%15))*ms;
        std::optional<Temperature> observed;
        std::optional<Correction> resolution;
        if (!lost(scene,i)) {
            const auto decoded = wire::decode(data);
            r.received += data.size();
            const auto t0 = Clock::now();
            if (path.graph.publish(path.topic,decoded.sample) != Result::accepted)
                throw std::logic_error("native_publish");
            const auto d = path.graph.next();
            const auto t1 = Clock::now();
            if (!d.sample || d.sample->sequence != i || d.sample->stamp_ns != truth.stamp_ns ||
                d.sample->celsius != truth.celsius || d.sample->variance != truth.variance)
                throw std::logic_error("observation_changed");
            observed = *d.sample;
            if (extension) {
                const auto change = extension->display.observe(*observed,local_time(scene,i*step+delay));
                resolution = change.closed;
                if (change.issued) {
                    extension->relay(*change.issued);
                    ++r.issued;
                }
                if (change.withheld == Why::clock) ++r.rejected_clock;
                if (change.withheld == Why::cooling || change.withheld == Why::uncertain) ++r.muted;
            }
            const auto t2 = Clock::now();
            r.native.add(double(std::chrono::duration_cast<std::chrono::nanoseconds>(t1-t0).count()));
            r.enhanced.add(double(std::chrono::duration_cast<std::chrono::nanoseconds>(t2-t0).count()));
            r.delays.add(double(delay)/double(ms));
            r.last_id = i;
            r.last_stamp = observed->stamp_ns;
            ++r.delivered;
        } else if (extension) {
            resolution = extension->display.expire(local_time(scene,i*step+60*ms));
        }
        if (resolution) r.resolve(*resolution);
        if (measure && opt.trace) frame(i,p,resolution,observed,held,truth,delay);
        if (observed) held = observed;
    }
    if (extension) {
        if (const auto c = extension->display.reset()) { ++r.unresolved; r.resolve(*c); }
    }
    const auto elapsed = std::chrono::duration<double>(Clock::now()-begin).count();
    const auto cpu_s = platform::cpu_seconds()-cpu;
    const auto peak = platform::peak_bytes();
    const auto& queue = path.graph.inbox(0).metrics();
    if (queue.delivered != r.delivered || queue.dropped || queue.rejected || r.errors.n != n-1 ||
        r.issued != r.matched+r.expired+r.invalidated ||
        (extension && extension->hints.inbox(0).metrics().delivered != r.issued))
        throw std::logic_error("accounting");
    if (!measure) return;
    r.errors.order();
    r.estimates.order();
    std::cout << "{\"event\":\"summary\",\"version\":\"" << rove::version
              << "\",\"model\":\"" << opt.model << "\",\"scene\":\"" << opt.scene
              << "\",\"count\":" << n << ",\"warmup\":" << warm << ",\"scored\":" << r.errors.n
              << ",\"observed\":" << r.delivered << ",\"lost\":" << n-r.delivered
              << ",\"last_id\":" << r.last_id << ",\"last_stamp_ns\":" << r.last_stamp
              << ",\"issued\":" << r.issued << ",\"shown\":" << r.used << ",\"in_scale\":" << r.in_scale
              << ",\"matched\":" << r.matched << ",\"exceeded\":" << r.exceeded
              << ",\"expired\":" << r.expired << ",\"invalidated\":" << r.invalidated
              << ",\"unresolved_at_end\":" << r.unresolved << ",\"muted\":" << r.muted
              << ",\"clock_rejections\":" << r.rejected_clock << ",\"mae_c\":" << r.errors.mean()
              << ",\"rmse_c\":" << std::sqrt(r.errors.squares/double(r.errors.n))
              << ",\"p95_error_c\":" << r.errors.pct(95) << ",\"hint_mae_c\":";
    if (r.estimates.n) std::cout << r.estimates.mean();
    else std::cout << "null";
    r.delays.percentiles("sim_delay_ms");
    r.native.percentiles("native_ns");
    r.enhanced.percentiles("processed_ns");
    std::cout << ",\"sent_bytes\":" << r.encoded << ",\"received_bytes\":" << r.received
              << ",\"additional_wire_bytes\":0,\"wall_s\":" << elapsed << ",\"cpu_s\":" << cpu_s
              << ",\"cpu_pct\":" << cpu_s*100/elapsed << ",\"peak_bytes\":" << peak
              << ",\"observed_per_s\":" << double(r.delivered)/elapsed << "}\n";
}
} // namespace
int main(int argc,char** argv) {
    try {
        std::signal(SIGINT,interrupt);
#ifndef _WIN32
        std::signal(SIGPIPE,SIG_IGN);
#endif
        std::cout << std::setprecision(15);
        if (argc == 2 && std::string(argv[1]) == "version") { std::cout << rove::version << '\n'; return 0; }
        if (argc == 2 && std::string(argv[1]) == "help") {
            std::cout << about << " " << rove::version << "\n"
                      << "Simulation only. Default is hold-last, predictions off.\n"
                      << "rove-preview [--model hold|trend|seasonal] [--count 2..500000] [--trace]\n"
                      << "             [--scene periodic|step|mismatch|irregular|loss|burst|late|fast|slow|veto]\n"
                      << "--trace emits a retrospective record per tick, up to 4096 ticks.\n";
            return 0;
        }
        const auto args = options(argc,argv);
        exercise(args,warm,false);
        if (!stop) exercise(args,args.count,true);
        std::cout.flush();
        if (stop) return 130;
        return std::cout ? 0 : 2;
    } catch (const std::exception& e) {
        std::cerr << "preview: " << e.what() << '\n';
        return 2;
    }
}
