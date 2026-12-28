// SPDX-License-Identifier: MIT
// Synthetic world-aligned sensor only. No rotation or gravity in this fixture.
#include <rove/imu.hpp>
#include <iostream>

int main() {
    using namespace rove;
    ImuRuntime graph;
    const auto source = graph.add_node("/lesson/source");
    const auto sink = graph.add_node("/lesson/export");
    const auto topic = graph.advertise(source, "/lesson/imu");
    const auto reader = graph.subscribe(sink, "/lesson/imu", 1, Overflow::reject);
    graph.transition(source, State::active);
    graph.transition(sink, State::active);
    std::cout << "schema,source,stream,device,clock,origin_ns,drift_ppm,frame,seq,n,"
                 "source_ns,received_ns,flags,x,y,vx,vy,ax,ay,cx,cy,battery,gray8\n";
    for (unsigned i = 1; i <= 9; ++i) {
        Imu v;
        v.sequence = i;
        v.stamp_ns = (i-1)*12500000ULL;
        v.frame_id = "lesson_imu";
        v.frame = ImuFrame::right_handed_flu_enu;
        v.angular_unit = AngularRateUnit::radians_per_second;
        v.acceleration_unit = AccelerationUnit::metres_per_second_squared;
        v.orientation_xyzw = {0,0,0,1};
        v.linear_acceleration = {i/8.0, -double(i)/16, 0};
        if (graph.publish(topic, v) != Result::accepted) return 1;
        const auto x = graph.take(reader);
        if (!x) return 1;
        std::cout << "kinet.recording/1,synthetic,imu,lesson.imu,local,0,0,world_xy,A,"
                  << (x->sequence-1) << ',' << x->stamp_ns << ',' << x->stamp_ns+1000000
                  << ",,,,,," << x->linear_acceleration[0] << ','
                  << x->linear_acceleration[1] << ",,,,\n";
    }
    return std::cout.flush() ? 0 : 1;
}
