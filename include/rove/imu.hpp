// SPDX-License-Identifier: MIT
#pragma once
#include "runtime.hpp"

namespace rove {
// A deliberately narrow SI profile for synthetic, in-process data.
// No device API, transport codec or ROS headers are required.
using Covariance3 = std::array<double,9>;
enum class CovarianceState { invalid, unavailable, unknown, known };
enum class AngularRateUnit { unspecified, radians_per_second, degrees_per_second };
enum class AccelerationUnit { unspecified, metres_per_second_squared, standard_gravity };
enum class ImuFrame { unspecified, right_handed_flu_enu };

// A covariance is symmetric and positive semidefinite. Check each pair first,
// then the determinant of the scale-free correlation matrix. A zero diagonal
// forces its whole row and column to vanish. This avoids large raw products.
inline CovarianceState covariance_state(const Covariance3& v) noexcept {
    using State = CovarianceState;
    bool zero=true;
    for (double x:v) {
        if (!std::isfinite(x) || std::abs(x)>1.0e12) return State::invalid;
        if (x!=0.0) zero=false;
    }
    if (zero) return State::unknown;
    if (v[0]==-1.0) {
        for (std::size_t i=1;i<v.size();++i) if (v[i]!=0.0) return State::invalid;
        return State::unavailable;
    }
    if (v[0]<0 || v[4]<0 || v[8]<0 || v[1]!=v[3] || v[2]!=v[6] || v[5]!=v[7])
        return State::invalid;
    constexpr double tol=64*std::numeric_limits<double>::epsilon();
    auto correlation=[tol](double x,double y,double xy) noexcept {
        if (xy==0) return 0.0;
        const double scale=std::sqrt(x)*std::sqrt(y);
        if (scale==0 || std::abs(xy)>scale*(1+tol)) return 2.0;
        return xy/scale;
    };
    const auto a=correlation(v[0],v[4],v[1]);
    const auto b=correlation(v[0],v[8],v[2]);
    const auto c=correlation(v[4],v[8],v[5]);
    if (std::abs(a)>1+tol || std::abs(b)>1+tol || std::abs(c)>1+tol ||
        1 + 2*a*b*c - a*a - b*b - c*c < -tol) return State::invalid;
    return State::known;
}

inline bool valid_imu_frame(const std::string& id) noexcept {
    if (id.empty() || id.size()>48) return false;
    for (std::size_t i=0;i<id.size();++i) {
        const auto c=id[i];
        if ((c>='a' && c<='z') || (c>='A' && c<='Z')) continue;
        if (i==0 || (c!='_' && (c<'0' || c>'9'))) return false;
    }
    return true;
}

struct Imu {
    std::uint64_t sequence=0;
    std::uint64_t stamp_ns=0;
    std::string frame_id;
    ImuFrame frame=ImuFrame::unspecified;
    AngularRateUnit angular_unit=AngularRateUnit::unspecified;
    AccelerationUnit acceleration_unit=AccelerationUnit::unspecified;
    std::array<double,4> orientation_xyzw{};
    std::array<double,3> angular_velocity{};
    std::array<double,3> linear_acceleration{};
    // Row-major x,y,z in rad^2, (rad/s)^2 and (m/s^2)^2 respectively.
    Covariance3 orientation_covariance{};
    Covariance3 angular_velocity_covariance{};
    Covariance3 linear_acceleration_covariance{};

    bool valid() const noexcept {
        if (sequence==0 || sequence>max_sequence || stamp_ns>max_time ||
            !valid_imu_frame(frame_id) || frame!=ImuFrame::right_handed_flu_enu ||
            angular_unit!=AngularRateUnit::radians_per_second ||
            acceleration_unit!=AccelerationUnit::metres_per_second_squared) return false;
        using CS = CovarianceState;
        const auto q=covariance_state(orientation_covariance);
        const auto w=covariance_state(angular_velocity_covariance);
        const auto a=covariance_state(linear_acceleration_covariance);
        if (q==CS::invalid || w==CS::invalid || a==CS::invalid ||
            (q==CS::unavailable && w==CS::unavailable && a==CS::unavailable)) return false;
        auto valid_vector=[](const std::array<double,3>& xyz,CS state) noexcept {
            for (double x:xyz)
                if (!std::isfinite(x) || std::abs(x)>1.0e6 ||
                    (state==CS::unavailable && x!=0)) return false;
            return true;
        };
        if (!valid_vector(angular_velocity,w) || !valid_vector(linear_acceleration,a)) return false;
        // A missing estimate uses an explicit zero placeholder in this profile.
        if (q==CS::unavailable) return orientation_xyzw==std::array<double,4>{};
        double norm2=0;
        for (double x:orientation_xyzw) {
            if (!std::isfinite(x) || std::abs(x)>1.000000001) return false;
            norm2+=x*x;
        }
        return std::abs(norm2-1.0)<=1e-9;
    }
};

using ImuRuntime = TypedRuntime<Imu>;
} // namespace rove
