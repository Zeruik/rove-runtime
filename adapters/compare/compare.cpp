// SPDX-License-Identifier: MIT
// One binary, one generated application message, two isolated execution paths.
#include <rove/runtime.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/temperature.hpp>
#include <sys/resource.h>
#include <unistd.h>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>

namespace {
using Value = sensor_msgs::msg::Temperature;
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;
constexpr int count = 2500000;
constexpr int warm = 20000;

void require(bool b, const char* reason) {
    if (!b) throw std::runtime_error(reason);
}

void isolation() {
    require(geteuid() != 0, "unprivileged user required");
    int n = 0;
    for (const auto& item : std::filesystem::directory_iterator("/sys/class/net")) {
        require(item.path().filename() == "lo", "loopback only");
        ++n;
    }
    require(n == 1, "expected loopback");
    auto env = [](const char* name) -> std::string {
        const auto* x = std::getenv(name);
        return x ? x : "";
    };
    require(env("ROS_DISTRO") == "jazzy" && env("ROS_DOMAIN_ID") == "47" &&
            env("RMW_IMPLEMENTATION") == "rmw_fastrtps_cpp" &&
            env("ROS_AUTOMATIC_DISCOVERY_RANGE") == "LOCALHOST" &&
            env("ROS_STATIC_PEERS").empty(), "isolated Jazzy lab required");
}

double cpu() {
    rusage u{};
    require(getrusage(RUSAGE_SELF,&u) == 0,"cpu");
    return u.ru_utime.tv_sec + u.ru_stime.tv_sec +
           (u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6;
}
std::uint64_t peak() {
    std::ifstream status("/proc/self/status");
    std::string key;
    while (status >> key) {
        if (key == "VmHWM:") {
            std::uint64_t kib = 0;
            std::string unit;
            if (status >> kib >> unit && unit == "kB" && kib) return kib * 1024;
            break;
        }
        status.ignore(std::numeric_limits<std::streamsize>::max(),'\n');
    }
    throw std::runtime_error("VmHWM");
}

// The synthetic epoch is one second per step. It is never used as a stopwatch.
struct Traits {
    static bool valid(const Value& v) noexcept {
        return v.header.stamp.sec > 0 && v.header.stamp.nanosec < 1000000000 &&
               v.header.frame_id == "lab_probe" && std::isfinite(v.temperature) &&
               std::isfinite(v.variance) && v.variance >= 0;
    }
    static std::uint64_t sequence(const Value& v) noexcept {
        return static_cast<std::uint64_t>(v.header.stamp.sec);
    }
    static std::uint64_t stamp_ns(const Value& v) noexcept {
        return sequence(v) * 1000000000 + v.header.stamp.nanosec;
    }
};
struct Consumer {
    int seen = 0;
    Clock::time_point received{};
    void accept(const Value::ConstSharedPtr& v) {
        received = Clock::now();
        ++seen;
        require(v && v->header.stamp.sec == seen && v->header.stamp.nanosec == 250000000 &&
                v->header.frame_id == "lab_probe" && v->temperature == 18.0 + (seen % 61) / 8.0 &&
                v->variance == 0.04, "order, data, gap or duplicate");
    }
};

struct Native {
    rove::TypedRuntime<Value,Traits> g;
    rove::Id topic{};
    Consumer sink;
    Native() {
        const auto tx = g.add_node("/source"), rx = g.add_node("/monitor");
        topic = g.advertise(tx,"/lab/temperature");
        g.subscribe(rx,"/lab/temperature",1,rove::Overflow::latest);
        g.transition(tx,rove::State::active);
        g.transition(rx,rove::State::active);
    }
    void transfer(const Value& v) {
        require(g.publish(topic,v) == rove::Result::accepted,"publish");
        sink.accept(g.next().sample);
    }
    void done() {
        const auto& q = g.inbox(0);
        require(q.metrics().delivered == count + warm && q.metrics().dropped == 0 &&
                q.metrics().rejected == 0 && q.queued() == 0 && g.topic(topic).gaps == 0,
                "native accounting");
    }
};

struct Jazzy {
    rclcpp::executors::SingleThreadedExecutor executor;
    rclcpp::Node::SharedPtr tx, rx;
    Consumer sink;
    rclcpp::Publisher<Value>::SharedPtr pub;
    rclcpp::Subscription<Value>::SharedPtr sub;
    Jazzy() {
        rclcpp::NodeOptions opts;
        opts.use_intra_process_comms(true).start_parameter_services(false)
            .start_parameter_event_publisher(false).enable_rosout(false);
        tx = std::make_shared<rclcpp::Node>("source",opts);
        rx = std::make_shared<rclcpp::Node>("monitor",opts);
        auto qos = rclcpp::QoS(rclcpp::KeepLast(1)).best_effort().durability_volatile();
        pub = tx->create_publisher<Value>("/lab/temperature",qos);
        sub = rx->create_subscription<Value>("/lab/temperature",qos,
            [this](Value::ConstSharedPtr v) { sink.accept(v); });
        executor.add_node(tx);
        executor.add_node(rx);
        const auto stop = Clock::now() + 5s;
        while (pub->get_intra_process_subscription_count() != 1 || pub->get_subscription_count() != 1) {
            require(Clock::now() < stop,"missing local match");
            executor.spin_once(1ms);
        }
    }
    void transfer(const Value& v) {
        pub->publish(v);
        for (int i=0; sink.seen != v.header.stamp.sec; ++i) {
            require(i < 100,"bounded executor wait");
            executor.spin_once(1ms);
        }
    }
    void done() {
        executor.spin_some(10ms);
        require(pub->get_intra_process_subscription_count() == 1 &&
                pub->get_subscription_count() == 1, "unexpected remote subscription");
    }
};

template<class Engine>
void run(const std::string& name) {
    Engine engine;
    std::vector<std::int64_t> lat(count);
    Value v;
    v.header.frame_id = "lab_probe";
    v.header.stamp.nanosec = 250000000;
    v.variance = 0.04;
    auto step = [&](int i) {
        v.header.stamp.sec = i;
        v.temperature = 18.0 + (i % 61) / 8.0;
        const auto begin = Clock::now();
        engine.transfer(v);
        require(engine.sink.seen == i, "missing delivery");
        return std::chrono::duration_cast<std::chrono::nanoseconds>(engine.sink.received-begin).count();
    };
    for (int i=1; i<=warm; ++i) step(i);
    const auto before_cpu = cpu();
    const auto start = Clock::now();
    for (int i=0; i<count; ++i) lat[i] = step(warm+i+1);
    const double wall = std::chrono::duration<double>(Clock::now()-start).count();
    const auto used = cpu()-before_cpu;
    const auto high = peak();
    engine.done();
    require(engine.sink.seen == count+warm, "incorrect total");
    std::sort(lat.begin(),lat.end());
    auto p = [&](int percent){ return lat[(count * percent + 99)/100 - 1]; };
    std::cout << std::setprecision(12)
              << "{\"path\":\"" << name << "\",\"count\":" << count << ",\"warmup\":" << warm
              << ",\"verified\":" << engine.sink.seen-warm << ",\"object_bytes\":" << sizeof(Value)
              << ",\"p50_ns\":" << p(50) << ",\"p95_ns\":" << p(95) << ",\"p99_ns\":" << p(99)
              << ",\"throughput\":" << count/wall << ",\"cpu_pct\":" << used*100/wall
              << ",\"peak_bytes\":" << high << ",\"cpu_s\":" << used << ",\"wall_s\":" << wall
              << ",\"missing\":0,\"duplicates\":0}\n";
}
} // namespace

int main(int argc, char** argv) {
    try {
        isolation();
        require(argc == 2, "expected rove or jazzy");
        const std::string mode = argv[1];
        if (mode == "rove") run<Native>(mode);
        else if (mode == "jazzy") {
            rclcpp::init(0,nullptr);
            run<Jazzy>(mode);
            rclcpp::shutdown();
        } else throw std::invalid_argument("mode");
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "comparison failed: " << e.what() << '\n';
        return 1;
    }
}
