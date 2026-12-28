// SPDX-License-Identifier: MIT
#include <rove/imu.hpp>
#include "../adapters/imu/fixtures.hpp"
#include <iomanip>
#include <iostream>
#include <limits>

namespace {
using namespace rove;
using CS = CovarianceState;
unsigned checks=0;
void check(bool ok,const char* condition) {
    ++checks;
    if (!ok) throw std::logic_error(condition);
}
#define CHECK(condition) check((condition),#condition)

void covariance() {
    Covariance3 c{};
    CHECK(covariance_state(c)==CS::unknown);
    c[0]=-1;
    CHECK(covariance_state(c)==CS::unavailable);
    for (std::size_t i=1;i<c.size();++i) {
        c[i]=0.125;
        CHECK(covariance_state(c)==CS::invalid);
        c[i]=0;
    }
    c={1,1,1, 1,1,1, 1,1,1};
    CHECK(covariance_state(c)==CS::known); // singular but positive semidefinite
    c={4,1,-1, 1,5,2, -1,2,9};
    CHECK(covariance_state(c)==CS::known);
    c[3]=2;
    CHECK(covariance_state(c)==CS::invalid);
    c={1,0.9,0.9, 0.9,1,-0.9, 0.9,-0.9,1};
    CHECK(covariance_state(c)==CS::invalid); // pairwise bounds alone are insufficient
    c={0,1,0, 1,1,0, 0,0,1};
    CHECK(covariance_state(c)==CS::invalid);
    c={0,0,0, 0,1,-2, 0,-2,4};
    CHECK(covariance_state(c)==CS::known);
    c[4]=-1;
    CHECK(covariance_state(c)==CS::invalid);
    c={1e12,0,0, 0,1e-18,0, 0,0,1e-20};
    CHECK(covariance_state(c)==CS::known);
    c[0]=std::nextafter(1e12,2e12);
    CHECK(covariance_state(c)==CS::invalid);
    for (auto extreme:{std::numeric_limits<double>::infinity(),
                       -std::numeric_limits<double>::infinity(),
                       std::numeric_limits<double>::quiet_NaN()}) {
        for (std::size_t i=0;i<9;++i) {
            c={};
            c[i]=extreme;
            CHECK(covariance_state(c)==CS::invalid);
        }
    }
}

void profile() {
    CHECK(!Imu{}.valid());
    auto v=imu_lab::sample(2,false);
    CHECK(v.valid());
    auto bad=[&](auto change) {
        auto altered=v;
        change(altered);
        CHECK(!altered.valid());
    };
    for (auto name:{"","/imu","imu/frame","1imu","_imu","imu x","..","imu\n"}) {
        bad([&](auto& a){a.frame_id=name;});
    }
    CHECK(valid_imu_frame(std::string(48,'x')));
    CHECK(!valid_imu_frame(std::string(49,'x')));
    CHECK(!valid_imu_frame(std::string("imu\0x",5)));
    bad([](auto& a){a.frame=ImuFrame::unspecified;});
    bad([](auto& a){a.angular_unit=AngularRateUnit::degrees_per_second;});
    bad([](auto& a){a.acceleration_unit=AccelerationUnit::standard_gravity;});
    bad([](auto& a){a.angular_unit=AngularRateUnit::unspecified;});
    bad([](auto& a){a.acceleration_unit=AccelerationUnit::unspecified;});
    bad([](auto& a){a.sequence=0;});
    bad([](auto& a){a.sequence=max_sequence+1;});
    bad([](auto& a){a.stamp_ns=max_time+1;});
    bad([](auto& a){a.orientation_xyzw={};});
    bad([](auto& a){a.orientation_xyzw[0]=0.201;});
    bad([](auto& a){a.orientation_xyzw[3]=std::numeric_limits<double>::quiet_NaN();});
    bad([](auto& a){a.angular_velocity[1]=std::numeric_limits<double>::infinity();});
    bad([](auto& a){a.linear_acceleration[0]=std::numeric_limits<double>::quiet_NaN();});
    bad([](auto& a){a.angular_velocity[0]=std::nextafter(1e6,2e6);});
    bad([](auto& a){a.linear_acceleration[2]=-1.1e6;});
    bad([](auto& a){a.orientation_covariance={-1};});
    bad([](auto& a){a.angular_velocity_covariance={-1};});
    bad([](auto& a){a.linear_acceleration_covariance={-1};});
    bad([](auto& a){
        a.orientation_covariance=a.angular_velocity_covariance=a.linear_acceleration_covariance={-1};
        a.orientation_xyzw={};
        a.angular_velocity=a.linear_acceleration={};
    });
    v.stamp_ns=max_time;
    v.sequence=max_sequence;
    v.angular_velocity[0]=1e6;
    v.linear_acceleration[2]=-1e6;
    CHECK(v.valid());
}

void graph(bool reverse) {
    ImuRuntime g;
    const auto tx=g.add_node("/sim/generator"), rx=g.add_node("/sim/check");
    const auto topic=g.advertise(tx,"/sim/imu");
    const auto inbox=g.subscribe(rx,"/sim/imu",1,Overflow::reject);
    g.transition(tx,State::active);
    g.transition(rx,State::active);
    auto bad=imu_lab::sample(1,reverse);
    bad.angular_unit=AngularRateUnit::degrees_per_second;
    CHECK(g.publish(topic,bad)==Result::invalid);
    CHECK(g.topic(topic).last==0 && !g.take(inbox));
    std::array<unsigned,4> totals{};
    for (unsigned i=1;i<=1000;++i) {
        auto v=imu_lab::sample(i,reverse);
        CHECK(v.valid() && !imu_lab::equal(v,imu_lab::sample(i,!reverse)));
        for (const auto& c:{v.orientation_covariance,v.angular_velocity_covariance,
                            v.linear_acceleration_covariance}) ++totals[static_cast<unsigned>(covariance_state(c))];
        CHECK(g.publish(topic,v)==Result::accepted);
        if (i==1) CHECK(g.publish(topic,imu_lab::sample(2,reverse))==Result::full);
        v.frame_id="mutated";
        v.orientation_xyzw={};
        auto snapshot=g.take(inbox);
        CHECK(snapshot && imu_lab::equal(*snapshot,imu_lab::sample(i,reverse)));
    }
    CHECK(totals[static_cast<unsigned>(CS::unknown)]==600);
    CHECK(totals[static_cast<unsigned>(CS::unavailable)]==600);
    CHECK(totals[static_cast<unsigned>(CS::known)]==1800);
    auto old=imu_lab::sample(1000,reverse);
    CHECK(g.publish(topic,old)==Result::out_of_order);
    ++old.sequence;
    --old.stamp_ns;
    CHECK(g.publish(topic,old)==Result::out_of_order);
    const auto& q=g.inbox(inbox);
    CHECK(q.queued()==0 && q.metrics().delivered==1000 && q.metrics().rejected==1 &&
          q.metrics().dropped==0 && g.topic(topic).gaps==0 && g.topic(topic).accepted==1000);
}

// Optional text oracle for independent cross-language fixture checks. No ROS.
void vectors() {
    std::cout << std::setprecision(17);
    auto write=[](const auto& xs) { for (double x:xs) std::cout << ' ' << x; };
    for (bool direction:{false,true}) for (unsigned i=1;i<=1000;++i) {
        const auto s=imu_lab::sample(i,direction);
        std::cout << direction << ' ' << i << ' ' << s.stamp_ns << ' ' << s.frame_id;
        write(s.orientation_xyzw); write(s.orientation_covariance);
        write(s.angular_velocity); write(s.angular_velocity_covariance);
        write(s.linear_acceleration); write(s.linear_acceleration_covariance);
        std::cout << '\n';
    }
}
} // namespace

int main(int argc,char** argv) {
    try {
        if (argc==2 && std::string(argv[1])=="--vectors") { vectors(); return 0; }
        if (argc!=1) return 2;
        covariance();
        profile();
        graph(false);
        graph(true);
        std::cout << "{\"native_imu_checks\":" << checks << ",\"graph_samples\":2000}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "IMU check failed " << error.what() << '\n';
        return 1;
    }
}
