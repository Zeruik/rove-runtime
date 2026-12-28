// SPDX-License-Identifier: MIT
// Locked-step synthetic SI exchange. Never linked into the runtime.
#include "fixtures.hpp"
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <chrono>
#include <iostream>
#include <unistd.h>
#include <filesystem>
#include <cstdlib>

namespace {
using Msg = sensor_msgs::msg::Imu;
using namespace rove;
using namespace std::chrono_literals;
void require(bool ok,const char* reason) {
    if (!ok) throw std::runtime_error(reason);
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

Msg encode(const Imu& v) {
    require(v.valid() && v.stamp_ns/1000000000ULL<=2147483647,"invalid source");
    Msg m;
    m.header.frame_id=v.frame_id;
    m.header.stamp.sec=v.stamp_ns/1000000000ULL;
    m.header.stamp.nanosec=v.stamp_ns%1000000000ULL;
    auto vector=[](auto& to,const auto& a) { to.x=a[0]; to.y=a[1]; to.z=a[2]; };
    vector(m.orientation,v.orientation_xyzw);
    m.orientation.w=v.orientation_xyzw[3];
    vector(m.angular_velocity,v.angular_velocity);
    vector(m.linear_acceleration,v.linear_acceleration);
    m.orientation_covariance=v.orientation_covariance;
    m.angular_velocity_covariance=v.angular_velocity_covariance;
    m.linear_acceleration_covariance=v.linear_acceleration_covariance;
    return m;
}

struct Receiver {
    uint64_t last=0, visible=0, sequence=0;
    // Only this lab's pre-agreed simulation clock and peer frame.
    bool accept(const Msg& m,uint64_t now,bool lab_clock,Imu& out) {
        if (!lab_clock || now<visible) return false;
        visible=now;
        const auto& t=m.header.stamp;
        if (t.sec<0 || t.nanosec>=1000000000 || m.header.frame_id!="peer_imu") return false;
        const auto stamp=uint64_t(t.sec)*1000000000ULL+t.nanosec;
        if (stamp<=last || stamp>now || now-stamp>=9000000) return false;
        Imu v;
        v.frame_id=m.header.frame_id;
        v.sequence=sequence+1;
        v.stamp_ns=stamp;
        v.frame=ImuFrame::right_handed_flu_enu;
        v.angular_unit=AngularRateUnit::radians_per_second;
        v.acceleration_unit=AccelerationUnit::metres_per_second_squared;
        const auto& q=m.orientation;
        v.orientation_xyzw={q.x,q.y,q.z,q.w};
        auto vector=[](const auto& a) { return std::array<double,3>{a.x,a.y,a.z}; };
        v.angular_velocity=vector(m.angular_velocity);
        v.linear_acceleration=vector(m.linear_acceleration);
        v.orientation_covariance=m.orientation_covariance;
        v.angular_velocity_covariance=m.angular_velocity_covariance;
        v.linear_acceleration_covariance=m.linear_acceleration_covariance;
        if (!v.valid()) return false;
        out=v;
        last=stamp;
        ++sequence;
        return true;
    }
};

void negatives() {
    Receiver r;
    Imu v;
    auto a=imu_lab::sample(1,true), b=imu_lab::sample(2,true), c=imu_lab::sample(3,true);
    auto m=encode(a);
    require(!r.accept(m,a.stamp_ns,false,v) && !r.accept(m,a.stamp_ns-1,true,v),"clock");
    require(r.accept(m,a.stamp_ns,true,v) && !r.accept(m,a.stamp_ns,true,v),"duplicate");
    m=encode(b);
    m.header.frame_id="unknown";
    require(!r.accept(m,b.stamp_ns,true,v),"frame");
    m=encode(b);
    m.header.stamp.nanosec=1000000000;
    require(!r.accept(m,b.stamp_ns,true,v),"nanosecond");
    require(!r.accept(encode(b),c.stamp_ns,true,v) &&
            !r.accept(encode(b),b.stamp_ns,true,v) && imu_lab::equal(v,a),"expiry and rollback");
    require(r.accept(encode(c),c.stamp_ns,true,v) && v.sequence==2 &&
            !r.accept(encode(b),c.stamp_ns,true,v) && v.stamp_ns==c.stamp_ns,"recovery");
}

struct Channel {
    ImuRuntime graph;
    size_t topic, inbox, rx, display;
    unsigned archived=0, displayed=0, discarded=0, protected_attempts=0;
    Channel() {
        auto tx=graph.add_node("/lab/source");
        rx=graph.add_node("/lab/sink");
        topic=graph.advertise(tx,"/lab/imu");
        inbox=graph.subscribe(rx,"/lab/imu",1,Overflow::reject);
        display=graph.subscribe_display(rx,"/lab/imu",1,Overflow::reject);
        graph.transition(tx,State::active);
        graph.transition(rx,State::active);
    }
    Imu pass(const Imu& v) {
        require(graph.publish(topic,v)==Result::accepted,"graph publish");
        // Pause with both copies queued. Permission is per subscription, even
        // when the display and ordinary archive share the same reader node.
        if (v.sequence==1) {
            graph.transition(rx,State::paused);
            require(graph.discard_paused(display)==1,"display backlog");
            ++discarded;
            try {
                (void)graph.discard_paused(inbox);
            } catch (const std::logic_error&) {
                ++protected_attempts;
            }
            require(protected_attempts==1,"archive discard allowed");
            graph.transition(rx,State::active);
            require(!graph.take(display),"stale display after resume");
        } else {
            auto copy=graph.take(display);
            require(copy && imu_lab::equal(*copy,v),"resumed display mismatch");
            ++displayed;
        }
        auto x=graph.take(inbox);
        require(x && imu_lab::equal(*x,v),"graph snapshot");
        ++archived;
        return *x;
    }
    void verify(const char* direction,unsigned limit) const {
        require(archived==limit && displayed==limit-1 && discarded==1 &&
                protected_attempts==1,"IMU display and archive counts");
        std::cout<<"IMU "<<direction<<" archive_verified="<<archived
                 <<" archive_discard_denied="<<protected_attempts
                 <<" display_discarded="<<discarded<<" display_verified_after_resume="
                 <<displayed<<std::endl;
    }
};
}

int main(int argc,char** argv) {
    try {
        isolation();
        negatives();
        const bool restart=argc==2 && std::string(argv[1])=="--restart";
        require(argc==1 || restart,"lab arguments");
        rclcpp::init(1,argv);
        auto node=std::make_shared<rclcpp::Node>("rove_imu_lab");
        Channel from_peer,to_peer;
        Receiver r;
        auto pub=node->create_publisher<Msg>("/rove_lab/imu/out",10);
        unsigned sent=0, received=0, refused=0;
        const unsigned limit=restart ? 4 : 1000;
        // On restart the peer deliberately skips capture 3 and sends three
        // bad frames before the valid reply to request 3.
        const std::array<unsigned,4> captures{1,2,4,5};
        auto sub=node->create_subscription<Msg>("/rove_lab/imu/in",10,
            [&](Msg::ConstSharedPtr m) {
                require(received+1==sent && sent<=limit,"unsolicited input");
                const auto capture=restart ? captures.at(sent-1) : sent;
                auto expected=imu_lab::sample(capture,true);
                const auto tick=expected.stamp_ns+1000000;
                expected.sequence=sent;
                Imu v;
                if (restart && sent==3 && refused<3) {
                    const auto previous=r.last;
                    const auto previous_count=r.sequence;
                    const std::array<int64_t,3> offsets{2000000,-8000000,-18000000};
                    const auto& stamp=m->header.stamp;
                    const auto ns=int64_t(stamp.sec)*1000000000+stamp.nanosec;
                    require(ns==int64_t(expected.stamp_ns)+offsets.at(refused) &&
                            !r.accept(*m,tick,true,v) && r.last==previous &&
                            r.sequence==previous_count && !from_peer.graph.take(from_peer.inbox),
                            "skew or replay accepted");
                    ++refused;
                    return;
                }
                require(r.accept(*m,tick,true,v) &&
                        imu_lab::equal(from_peer.pass(v),expected),"peer mismatch");
                ++received;
            });
        rclcpp::executors::SingleThreadedExecutor executor;
        executor.add_node(node);
        const auto end=std::chrono::steady_clock::now()+75s;
        while (received<limit) {
            require(std::chrono::steady_clock::now()<end,"exchange timeout");
            if (sent==received && pub->get_subscription_count()==1 && sub->get_publisher_count()==1)
                pub->publish(encode(to_peer.pass(imu_lab::sample(++sent,false))));
            executor.spin_once(10ms);
        }
        require(r.sequence==limit && refused==(restart ? 3u : 0u),"delivery counts");
        from_peer.verify("in",limit);
        to_peer.verify("out",limit);
        if (restart) std::cout<<"IMU restart skipped=1 skew_replay_rejected=3 recovered=2"<<std::endl;
        rclcpp::shutdown();
        std::cout<<"IMU graph in="<<r.sequence<<" out="<<sent<<" local negative cases passed\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<'\n';
        return 1;
    }
}
