// SPDX-License-Identifier: MIT
#include <rove/visibility.hpp>
#include <iostream>
using namespace rove::preview;
constexpr Ns ms = 1000000;
void check(bool ok) { if (!ok) throw std::logic_error("causal visibility"); }
int main() {
    static_assert(!std::is_convertible_v<Persistence,rove::Temperature>);
    const VisibleObservation a{{1,980*ms,20,0.04},985*ms};
    const VisibleObservation b{{2,990*ms,24,0.04},1008*ms};
    const VisibleObservation truth{{3,1010*ms,24,0.04},1016*ms};
    Timeline t;
    std::optional<Resolution> c;
    check(t.receive(a,c) && !c);
    const auto baseline = t.latest()->sample.celsius;
    auto f = t.issue(1000*ms,1011*ms,1010*ms,1020*ms);
    check(f && f->source.sample.celsius == baseline && f->source.visible_ns == 985*ms);
    check(t.receive(b,c) && !c && t.latest()->sample.sequence == 2);
    check(!t.render(1010*ms,true) && !t.render(1011*ms));
    auto visible = t.render(1011*ms,true);
    check(visible && visible->source.sample.sequence == 1);
    check(t.receive(truth,c) && c && c->residual_c == 4 && !t.render(1016*ms,true));
    check(t.latest()->sample.sequence == 3 && !t.render(1011*ms,true));
    // Deliberately invalid retrospective split, only for detecting look-ahead.
    double leaky = 0;
    for (const auto& v : {a,b,truth}) if (v.sample.stamp_ns <= 1000*ms) leaky = v.sample.celsius;
    check(truth.sample.celsius - baseline == 4 && truth.sample.celsius - leaky == 0);
    t.reset();
    check(!t.issue(1000*ms,1000*ms,1010*ms,1020*ms));
    t.reset();
    check(t.receive(a,c) && !c);
    auto again = t.issue(1000*ms,1000*ms,1010*ms,1015*ms);
    check(again && again->session != f->session);
    check(!t.render(1015*ms,true) && !t.render(1010*ms,true));
    check(t.receive(truth,c) && !c);
    std::cout << "PASS baseline_error_c=4 persistence_error_c=4 leaky_capture_error_c=0 corrected_ms=1016\n";
}
