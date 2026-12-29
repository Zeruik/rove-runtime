// SPDX-License-Identifier: MIT
#include <rove/display_lease.hpp>
#include <iostream>
#include <stdexcept>

using namespace rove::delivery::v1;
using T=rove::Temperature;
void check(bool ok) { if(!ok) throw std::logic_error("display contract"); }
Receipt<T> live(Time n,Time stamp) { return {Code::live,T{n,stamp,21,0.04},n}; }

int main() {
    DisplayLease<T> s(45,200);
    check(s.present(live(1,0),0)==Paint::shown && s.deadline()==46);
    check(s.current(45) && !s.current(46) && !s.current(47));
    check(s.present(live(2,0),48)==Paint::expired && !s.current(49));
    check(s.present(live(3,50),50)==Paint::shown);
    auto old=live(4,51);
    old.code=Code::history;
    check(s.present(old,51)==Paint::refused && s.current(51)->sequence==3);
    check(s.present(live(3,51),52)==Paint::refused);
    check(s.present(live(4,190),190)==Paint::shown && s.deadline()==200);
    check(s.current(199) && !s.current(200));
    check(s.present(live(5,200),201)==Paint::revoked);
    DisplayLease<T> rewind(45);
    check(rewind.present(live(1,50),60)==Paint::shown);
    check(!rewind.current(59) && !rewind.current(61));
    check(rewind.present(live(2,61),62)==Paint::revoked);
    DisplayLease<T> revoked(45);
    check(revoked.present(live(1,10),10)==Paint::shown);
    check(revoked.revoke()==Paint::revoked && !revoked.current(11));
    check(revoked.present(live(2,12),12)==Paint::revoked);
    DisplayLease<T> limit(rove::max_time);
    check(limit.present(live(1,rove::max_time-1),rove::max_time-1)==Paint::shown);
    check(limit.deadline()==rove::max_time && !limit.current(rove::max_time));
    std::cout<<"Display lease edges passed\n";
}
