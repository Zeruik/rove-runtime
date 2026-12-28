// SPDX-License-Identifier: MIT
#pragma once
#include <rove/imu.hpp>
#include <stdexcept>

// Deterministic field-exchange fixtures only. The independent Python peer
// computes its expected fields without linking to Rove or reading this file.
namespace imu_lab {
inline rove::Imu sample(std::uint64_t sequence,bool from_peer) {
    if (!sequence || sequence>1000) throw std::invalid_argument("fixture_sequence");
    using namespace rove;
    Imu v;
    v.sequence=sequence;
    v.stamp_ns=from_peer ? 7993000456ULL+sequence*9000000ULL
                         : 2997000123ULL+sequence*4000000ULL;
    v.frame_id=from_peer ? "peer_imu" : "bench_imu";
    v.frame=ImuFrame::right_handed_flu_enu;
    v.angular_unit=AngularRateUnit::radians_per_second;
    v.acceleration_unit=AccelerationUnit::metres_per_second_squared;
    const double n=static_cast<double>(sequence);
    if (from_peer) {
        v.orientation_xyzw={-0.4,0.4,0.8,0.2};
        v.angular_velocity={-n/2048,n/256,-0.125};
        v.linear_acceleration={-0.125,n/64,9.875};
    } else {
        v.orientation_xyzw={0.2,0.4,-0.4,0.8};
        v.angular_velocity={n/1024,-n/512,0.03125};
        v.linear_acceleration={0.375,-n/128,9.75};
    }
    auto block=[=](unsigned index,auto& values,Covariance3& matrix) {
        const auto phase=(sequence+index+(from_peer ? 2 : 0))%5;
        if (phase==0) return; // measurement present, uncertainty unknown
        if (phase==1) {
            matrix[0]=-1;
            values={};
            return;
        }
        matrix={4,1,-1, 1,5,2, -1,2,9};
        const double scale=(index+1)/(from_peer ? 2048.0 : 4096.0);
        for (auto& entry:matrix) entry*=scale;
    };
    block(0,v.orientation_xyzw,v.orientation_covariance);
    block(1,v.angular_velocity,v.angular_velocity_covariance);
    block(2,v.linear_acceleration,v.linear_acceleration_covariance);
    return v;
}
inline bool equal(const rove::Imu& a,const rove::Imu& b) {
    return a.sequence==b.sequence && a.stamp_ns==b.stamp_ns && a.frame_id==b.frame_id &&
           a.frame==b.frame && a.angular_unit==b.angular_unit &&
           a.acceleration_unit==b.acceleration_unit && a.orientation_xyzw==b.orientation_xyzw &&
           a.angular_velocity==b.angular_velocity && a.linear_acceleration==b.linear_acceleration &&
           a.orientation_covariance==b.orientation_covariance &&
           a.angular_velocity_covariance==b.angular_velocity_covariance &&
           a.linear_acceleration_covariance==b.linear_acceleration_covariance;
}
} // namespace imu_lab
