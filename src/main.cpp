// SPDX-License-Identifier: MIT
#include <csignal>
#include "bench.hpp"
#include "greenhouse.hpp"
#include <charconv>
#include <fstream>
#include <deque>
#include <thread>

namespace {
using namespace rove;
volatile std::sig_atomic_t stopped = 0;
extern "C" void request_stop(int) { stopped = 1; }

struct Args {
    std::map<std::string, std::string> values;
    explicit Args(const std::vector<std::string>& argv) {
        for (std::size_t i = 2; i < argv.size(); ++i) {
            const auto& key = argv[i];
            if (key.rfind("--",0) != 0 || values.count(key))
                throw std::invalid_argument("option_or_duplicate");
            if (key == "--json") { values.emplace(key,"true"); continue; }
            if (++i == argv.size() || argv[i].empty() || argv[i].rfind("--",0) == 0)
                throw std::invalid_argument("missing_option_value");
            values.emplace(key,argv[i]);
        }
    }
    std::string get(const std::string& key, const std::string& fallback = "") {
        auto it = values.find(key);
        if (it == values.end()) return fallback;
        auto value = it->second;
        values.erase(it);
        return value;
    }
    std::uint64_t number(const std::string& key, std::uint64_t fallback,
                         std::uint64_t minimum, std::uint64_t maximum) {
        const auto raw = get(key,std::to_string(fallback));
        std::uint64_t x{};
        const auto end = raw.data()+raw.size();
        const auto parsed = std::from_chars(raw.data(),end,x);
        if (parsed.ec != std::errc{} || parsed.ptr != end || x < minimum || x > maximum)
            throw std::invalid_argument("number_out_of_range");
        return x;
    }
    void check() const {
        if (!values.empty()) throw std::invalid_argument("unknown_option");
    }
};

void usage() {
    std::cout << "Rove Runtime " << version << R"(
  rove-runtime demo   [--count 12] [--period-ms 100] [--record room.rvr] [--scene room|greenhouse]
  rove-runtime graph  [--count 12] [--pace-ms 100] [--json]
  rove-runtime replay --input room.rvr [--json]
  rove-runtime bench  [--mode local|local_rvf] [--count 500000] [--warmup 20000]
  rove-runtime worker [--mode graph|codec] [--resume N] [--stamp NS]
  rove-runtime about | version | help

demo, graph and replay also accept --depth 5 --policy latest|reject --every 1
  --cancel-at N --pace-ms N --json. Simulation time is independent of real pacing.
  A recording contains the generated input stream before queue pressure.
  worker reads and writes binary RVF 1.0 on inherited pipes. Use tools/link.py.
  Local simulation only. No device access or network discovery.
)";
}

int worker(Args& args) {
    const auto mode = args.get("--mode","graph");
    if (args.values.count("--resume") != args.values.count("--stamp"))
        throw std::invalid_argument("incomplete_checkpoint");
    const auto resume = args.number("--resume",0,0,max_sequence);
    const auto stamp = args.number("--stamp",0,0,max_time);
    const auto warmup = args.number("--warmup",0,0,1000000);
    args.check();
    if (mode != "graph" && mode != "codec") throw std::invalid_argument("worker_mode");
    platform::binary_pipes();
    wire::Session session(resume,stamp,mode=="graph");
    wire::Frame input{};
    double start_cpu = platform::cpu_seconds();
    std::uint64_t turns = 0;
    auto report = [&](const char* status) {
        std::cerr << std::setprecision(12) << "{\"worker\":\"" << mode << "\",\"status\":\""
                  << status << "\",\"last\":" << session.last()
                  << ",\"delivered\":" << session.delivered()
                  << ",\"retries\":" << session.retries()
                  << ",\"cpu_s\":" << (platform::cpu_seconds()-start_cpu)
                  << ",\"peak_bytes\":" << platform::peak_bytes() << "}\n";
    };
    try {
        while (!stopped && wire::read_block(std::cin,input)) {
            auto answer = session.transact(input);
            std::cout.write(reinterpret_cast<const char*>(answer.data()),answer.size()).flush();
            if (!std::cout) throw std::runtime_error("ack_write");
            if (++turns == warmup) start_cpu = platform::cpu_seconds();
        }
        report(stopped ? "cancelled" : "closed");
    } catch (...) {
        report("failed");
        throw;
    }
    return stopped ? 130 : 0;
}

void pace(std::uint64_t ms) {
    while (ms && !stopped) {
        const auto chunk = std::min<std::uint64_t>(ms, 10);
        std::this_thread::sleep_for(std::chrono::milliseconds(chunk));
        ms -= chunk;
    }
}

int simulation(const std::string& cmd, Args& args) {
    const bool replay = cmd == "replay";
    const bool graph = cmd == "graph";
    const bool json = !args.get("--json").empty();
    const auto depth = args.number("--depth",5,1,4096);
    const auto policy = args.get("--policy","latest");
    if (policy != "latest" && policy != "reject") throw std::invalid_argument("queue_policy");
    const auto every = args.number("--every",1,1,100000);
    const auto wait = args.number("--pace-ms",graph ? 100 : 0,0,10000);
    const auto cancel = args.number("--cancel-at",0,0,100000);
    const auto scene = replay ? std::string{"room"} : args.get("--scene","room");
    if (scene != "room" && scene != "greenhouse") throw std::invalid_argument("scene");
    const bool greenhouse = scene == "greenhouse";
    if (greenhouse && args.values.count("--period-ms"))
        throw std::invalid_argument("greenhouse_fixed_tick");
    const auto period = replay ? 100 : args.number("--period-ms",greenhouse ? 1000 : 100,1,60000);
    auto count = replay ? 0 : args.number("--count",greenhouse ? 180 : 12,1,100000);
    const auto record = replay ? std::string{} : args.get("--record");
    const auto input = replay ? args.get("--input") : std::string{};
    args.check();
    if (!record.empty()) platform::require_local_path(record);
    if (!input.empty()) platform::require_local_path(input);
    std::vector<Temperature> samples;
    if (replay) {
        if (input.empty()) throw std::invalid_argument("input_required");
        const auto path = std::filesystem::u8path(input);
        std::error_code ec;
        if (!std::filesystem::is_regular_file(path,ec) || ec ||
            std::filesystem::file_size(path,ec) > 4800016 || ec)
            throw std::invalid_argument("input_file_or_size");
        std::ifstream file(path,std::ios::binary);
        if (!file) throw std::runtime_error("input_open");
        samples = wire::read_record(file);
        count = samples.size();
    }
    if (cancel >= count && cancel != 0) throw std::invalid_argument("cancel_before_end");
    if (!record.empty()) samples.reserve(static_cast<std::size_t>(count));
    Runtime lab;
    const auto source = lab.add_node(replay ? "/lab/replay" : "/lab/probe");
    const auto monitor = lab.add_node("/lab/monitor");
    const auto topic = lab.advertise(source,"/lab/temperature");
    const auto sub = lab.subscribe(monitor,"/lab/temperature",static_cast<std::size_t>(depth),
                                   policy == "latest" ? Overflow::latest : Overflow::reject);
    lab.period(source,static_cast<std::uint32_t>(period));
    lab.transition(source,State::active);
    lab.transition(monitor,State::active);
    SamplingJob job(count);
    Greenhouse room;
    const auto& q = lab.inbox(sub);
    const auto& t = lab.topic(topic);
    const auto& m = q.metrics();
    std::uint64_t produced = 0;
    std::deque<Steady::time_point> arrivals;
    std::int64_t last_wait = -1;
    if (!json) {
        std::cout << "Rove Runtime " << version << "  |  " << cmd << "  |  " << policy
                  << " depth=" << depth << "\n" << lab.node(source).name << " -> "
                  << t.name << " [Temperature/v1] -> " << lab.node(monitor).name << '\n';
    }
    auto take_one = [&]() {
        const auto d = lab.next();
        if (!d.sample) return;
        if (graph) {
            if (arrivals.empty()) throw std::logic_error("queue_tracker");
            last_wait = std::chrono::duration_cast<std::chrono::nanoseconds>(
                Steady::now() - arrivals.front()).count();
            arrivals.pop_front();
        }
        const auto& s = *d.sample;
        if (json) {
            std::cout << "{\"event\":\"sample\",\"sequence\":" << s.sequence
                      << ",\"stamp_ns\":" << s.stamp_ns << ",\"celsius\":" << std::setprecision(17)
                      << s.celsius << ",\"variance\":" << s.variance << "}\n";
        } else if (!graph) {
            std::cout << "  #" << s.sequence << "  t=" << s.stamp_ns << "ns  "
                      << std::setprecision(9) << s.celsius << " C  variance=" << s.variance << '\n';
        }
    };
    for (std::uint64_t i = 0; i < count; ++i) {
        if (stopped || (cancel && produced == cancel)) { job.cancel(); break; }
        auto s = replay ? samples[static_cast<std::size_t>(i)]
                              : job.step(lab.node(source).period_ms);
        if (greenhouse) s = room.observe(s);
        if (!record.empty()) samples.push_back(s);
        ++produced;
        const auto time_in = graph ? Steady::now() : Steady::time_point{};
        const auto result = lab.publish(topic,s);
        if (graph && result == Result::accepted) {
            if (arrivals.size() == depth) arrivals.pop_front();
            arrivals.push_back(time_in);
        }
        if (result != Result::accepted && result != Result::full)
            throw std::runtime_error("unexpected_publish_failure");
        if (produced % every == 0) take_one();
        if (graph) {
            if (json) {
                std::cout << "{\"event\":\"graph\",\"writer\":\"" << lab.node(source).name
                          << "\",\"reader\":\"" << lab.node(monitor).name
                          << "\",\"topic\":\"" << t.name << "\",\"state\":\""
                          << label(lab.node(source).state) << "\",\"sequence\":" << s.sequence
                          << ",\"last_delivery_ns\":" << last_wait
                          << ",\"queued\":" << q.queued() << ",\"delivered\":" << m.delivered
                          << ",\"dropped\":" << m.dropped << ",\"rejected\":" << m.rejected << "}\n";
            } else {
                std::cout << "  " << label(lab.node(source).state) << "  #" << s.sequence
                          << "  queued=" << q.queued() << "/" << depth << "  delivered=" << m.delivered
                          << "  dropped=" << m.dropped << "  rejected=" << m.rejected
                          << "  last_delivery_ns=" << last_wait << "\n";
            }
        }
        if ((graph || wait) && !std::cout.flush()) throw std::runtime_error("output_failed");
        if (i+1 < count && (!cancel || produced != cancel)) pace(wait);
    }
    const bool cancelled = stopped || produced < count;
    // Drain on success. Closing a cancelled reader accounts pending items as drops.
    if (!cancelled) while (q.queued()) take_one();
    lab.transition(source,State::closed);
    lab.transition(monitor,State::closed);
    if (!std::cout.flush()) throw std::runtime_error("output_failed");
    if (!record.empty() && !cancelled) platform::write_record(record,samples);
    const auto status = cancelled ? "cancelled" : "completed";
    if (json) {
        std::cout << "{\"event\":\"summary\",\"status\":\"" << status
                  << "\",\"produced\":" << produced << ",\"accepted\":" << t.accepted
                  << ",\"delivered\":" << m.delivered << ",\"dropped\":" << m.dropped
                  << ",\"rejected\":" << m.rejected << ",\"high_water\":" << m.high_water
                  << ",\"queued\":" << q.queued() << ",\"recorded\":"
                  << ((!record.empty() && !cancelled) ? produced : 0) << "}\n";
    } else {
        std::cout << status << "  produced=" << produced << "  delivered=" << m.delivered
                  << "  dropped=" << m.dropped << "  rejected=" << m.rejected
                  << "  high_water=" << m.high_water << '\n';
    }
    if (produced != m.delivered+m.dropped+m.rejected) throw std::logic_error("accounting");
    return cancelled ? 130 : 0;
}

int run(const std::vector<std::string>& argv) {
    std::signal(SIGINT,request_stop);
#ifdef SIGPIPE
    std::signal(SIGPIPE,SIG_IGN);
#endif
    const auto cmd = argv.size() > 1 ? argv[1] : "help";
    Args args(argv);
    if (cmd == "demo" || cmd == "graph" || cmd == "replay") return simulation(cmd,args);
    if (cmd == "worker") return worker(args);
    if (cmd == "bench") {
        const auto n = args.number("--count",500000,1,5000000);
        const auto warm = args.number("--warmup",20000,0,1000000);
        const auto mode = args.get("--mode","local");
        args.check();
        if (mode != "local" && mode != "local_rvf") throw std::invalid_argument("bench_mode");
        benchmark(static_cast<std::size_t>(n),static_cast<std::size_t>(warm),
                  mode == "local_rvf",stopped);
        return stopped ? 130 : 0;
    }
    args.check();
    if (cmd == "version" || cmd == "--version") std::cout << version << '\n';
    else if (cmd == "about") {
        std::cout << "Rove Runtime " << version << "\nTechABJ <zeruik@qq.com>\n"
                  << "Independent simulation middleware | SDK v0 | RVF 1.0 | RVR1\n";
    } else if (cmd == "help" || cmd == "--help") usage();
    else throw std::invalid_argument("unknown_command");
    return 0;
}
} // namespace

#ifdef _WIN32
int wmain(int argc, wchar_t** argv) {
#else
int main(int argc, char** argv) {
#endif
    try {
        std::vector<std::string> arguments;
        for (int i=0; i<argc; ++i) {
#ifdef _WIN32
            arguments.push_back(std::filesystem::path(argv[i]).u8string());
#else
            arguments.emplace_back(argv[i]);
#endif
        }
        // Reporting a failed stdout must never flush that same stream again.
        std::cerr.tie(nullptr);
        const auto status = run(arguments);
        if (!std::cout.flush()) throw std::runtime_error("output_failed");
        return status;
    } catch (const std::ios_base::failure&) {
        std::cerr << "rove-runtime: stream_failure\n";
        return 2;
    } catch (const std::filesystem::filesystem_error&) {
        std::cerr << "rove-runtime: file_error\n";
        return 2;
    } catch (const std::exception& e) {
        std::cerr << "rove-runtime: " << e.what() << '\n';
        return 2;
    }
}
