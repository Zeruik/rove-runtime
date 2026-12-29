// SPDX-License-Identifier: MIT
#pragma once
#include "delivery.hpp"

namespace rove::delivery::v1 {
enum class Paint { unchanged, shown, expired, refused, revoked, clock };
template<class T> class DisplayLease final {
    const Time age, lease;
    Time last{}, high{}, captured{}, until{};
    std::optional<T> value;
    bool closed{};
    Paint clear(Paint why) {
        value.reset();
        until=0;
        return why;
    }
public:
    explicit DisplayLease(Time max_age_ns,Time lease_until=max_time)
        :age(max_age_ns),lease(lease_until) {
        if(!age || age>max_time || !lease || lease>max_time)
            throw std::invalid_argument("display_lease");
    }
    // One renderer owns the slot. No cached value can be fetched without an age check.
    Time deadline() const { return until; }
    Paint revoke() { closed=true; return clear(Paint::revoked); }
    Paint advance(Time now) {
        if(now<last || now>max_time) {
            closed=true;
            return clear(Paint::clock);
        }
        last=now;
        if(closed || now>=lease) return revoke();
        if(value && now>=until) return clear(Paint::expired);
        return Paint::unchanged;
    }
    Paint present(const Receipt<T>& input,Time now) {
        const auto state=advance(now);
        if(closed) return state;
        if(input.code==Code::denied) return revoke();
        if(input.code==Code::clock) { closed=true; return clear(Paint::clock); }
        if(input.code==Code::stale) {
            high=std::max(high,input.sequence);
            return clear(Paint::expired);
        }
        if(input.code!=Code::live || !input.value) return Paint::refused;
        const auto& v=*input.value;
        if(!MessageTraits<T>::valid(v) || input.sequence!=MessageTraits<T>::sequence(v) ||
           input.sequence<=high) return Paint::refused;
        const auto stamp=MessageTraits<T>::stamp_ns(v);
        if(stamp>now || stamp<captured) return Paint::refused;
        high=input.sequence;
        captured=stamp;
        if(now-stamp>age) return clear(Paint::expired);
        until=age>=lease-stamp?lease:stamp+age+1;
        value=v;
        return Paint::shown;
    }
    std::optional<T> current(Time now) {
        advance(now);
        return value;
    }
};
} // namespace rove::delivery::v1
