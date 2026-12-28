// SPDX-License-Identifier: MIT
// Independent, bounded RFC 001 checks. Only in-memory synthetic observations.
#include <rove/prediction.hpp>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <type_traits>

namespace {
using namespace rove::preview;
using rove::Temperature;
static_assert(!std::is_convertible_v<Prediction, Temperature>);
static_assert(!std::is_convertible_v<Temperature, Prediction>);
unsigned checks = 0, failures = 0, groups = 0;

void require(bool ok, const char* detail) {
    ++checks;
    if (!ok) throw std::logic_error(detail);
}

template<class Test>
void test(const char* name, Test run) {
    ++groups;
    try {
        run();
    } catch (const std::exception& error) {
        std::cerr << "FAIL " << name << " / " << error.what() << '\n';
        ++failures;
    }
}

Policy settings() {
    Policy p;
    p.model = Model::trend;
    p.step = 100;
    p.ttl = 40;
    p.tolerance = 8;
    p.cycle = 4;
    p.max_uncertainty = 0.5;
    p.max_step = 0.25;
    return p;
}

Temperature point(Ns i, double value = 20.25) {
    return {i, i * 100, value, 0.015625}; // exact standard deviation of 1/8 degree
}

Prediction prime(Display& d) {
    const auto first = d.observe(point(1, 20.0), {110, 0});
    require(!first.issued && first.withheld == Why::warming, "one point cannot form a trend");
    const auto second = d.observe(point(2, 20.125), {210, 0});
    require(second.issued && !second.closed && second.issued->valid(), "missing second estimate");
    const auto p = *second.issued;
    require(p.source_sequence == 2 && p.source_ns == 200 && p.issued_ns == 210 &&
            p.target_sequence == 3 && p.target_ns == 300 && p.expires_ns == 340,
            "incorrect source, issue or target metadata");
    require(p.estimate_c == 20.25 && p.uncertainty_c == 0.125, "incorrect trend or scale");
    return p;
}

void unscored(const std::optional<Correction>& c, Why reason) {
    require(c && c->reason == reason && !c->residual_c, "missing or scored invalidation");
}

void clocks() {
    test("closed interval inside half-open window", [] {
        Display d(settings());
        const auto p = prime(d);
        // Enumerate every plausible actual tick independently of the implementation.
        for (int now = 289; now <= 350; ++now) {
            for (int error = 0; error <= 10; ++error) {
                bool expected = error <= 8;
                for (int actual = now - error; actual <= now + error; ++actual)
                    if (actual < 300 || actual >= 340) expected = false;
                require(permits(p, d.policy(), 3, {Ns(now), Ns(error)}) == expected,
                        "window differs from exhaustive tick oracle");
            }
        }
        require(!permits(p, d.policy(), 4, {310, 0}), "different target");
        require(!d.at(3, {307, 8}) && d.at(3, {308, 8}) && d.at(3, {331, 8}),
                "window lower/upper boundaries");
        require(!d.at(3, {332, 8}), "possible expiry is terminal");
    });
    test("read after expiry then rewind", [] {
        Display d(settings());
        prime(d);
        require(!d.at(3, {340, 0}), "expiry is exclusive");
        require(!d.at(3, {330, 0}), "expired hint reappeared");
        unscored(d.expire({341, 0}), Why::expired);
        require(!d.expire({342, 0}) && !d.reset(), "duplicate invalidation");
    });
    test("uncertainty narrows after possible expiry", [] {
        Display d(settings());
        prime(d);
        require(!d.at(3, {335, 5}), "upper edge must be excluded");
        require(!d.at(3, {336, 0}), "same hint resurrected as clock uncertainty shrank");
        unscored(d.observe(point(3), {337, 0}).closed, Why::expired);
    });
    test("render regression", [] {
        Display d(settings());
        prime(d);
        require(bool(d.at(3, {325, 0})), "initial render");
        require(!d.at(3, {324, 0}) && !d.at(3, {326, 0}), "rewind needs a reset");
        unscored(d.expire({327, 0}), Why::clock);
    });
    test("render skew is terminal", [] {
        Display d(settings());
        prime(d);
        require(!d.at(3, {310, 9}), "clock tolerance ignored");
        require(!d.at(3, {311, 0}), "hint resurrected after skew rejection");
        unscored(d.expire({312, 0}), Why::clock);
    });
    test("expiration ticks also advance time", [] {
        Display d(settings());
        prime(d);
        require(!d.expire({320, 0}), "too early to expire");
        const auto regressed = d.observe(point(3), {310, 0});
        require(regressed.withheld == Why::clock && !regressed.issued, "receipt predates render tick");
        unscored(regressed.closed, Why::clock);
        require(d.observe(point(3), {321, 0}).withheld == Why::warming, "valid retry denied");
    });
    test("bounded source clock retry", [] {
        Display d(settings());
        prime(d);
        const auto bad = d.observe(point(3), {304, 5});
        unscored(bad.closed, Why::clock);
        require(!bad.issued && bad.withheld == Why::clock, "fractionally early source accepted");
        const auto retry = d.observe(point(3), {305, 5});
        require(retry.withheld == Why::warming && !retry.closed, "rejected input consumed sequence");
        require(bool(d.observe(point(4), {410, 0}).issued), "fresh pair did not recover");
    });
    test("future sequence cannot poison state", [] {
        Display d(settings());
        prime(d);
        const Temperature poison{rove::max_sequence, rove::max_time, 20, 0.125};
        unscored(d.observe(poison, {209, 0}).closed, Why::clock);
        require(d.observe(point(3), {310, 0}).withheld == Why::warming, "future ID blocked valid stream");
    });
    test("stale history", [] {
        Display d(settings());
        require(d.observe(point(1), {195, 5}).withheld == Why::stale, "stale horizon admitted");
        const auto next = d.observe(point(2), {210, 0});
        require(!next.issued && next.withheld == Why::warming, "stale sample became a predictor");
    });
    test("late rejected payloads retire old previews", [] {
        auto malformed = point(3);
        malformed.variance = -1;
        auto older = point(3);
        older.stamp_ns = 199;
        for (const auto& bad : {point(2), malformed, older}) {
            Display d(settings());
            prime(d);
            const auto rejected = d.observe(bad, {345, 0});
            require(!rejected.issued && !rejected.closed &&
                    rejected.withheld == (bad.valid() ? Why::out_of_order : Why::malformed),
                    "rejected payload scored a correction");
            require(!d.at(3, {320, 0}), "rejected payload hid a valid expiry tick");
            unscored(d.expire({346, 0}), Why::expired);
            require(!d.expire({347, 0}), "duplicate expiry after invalid arrival");
        }
    });
    test("late truth is not scored", [] {
        Display d(settings());
        prime(d);
        const auto late = d.observe(point(3), {335, 5});
        unscored(late.closed, Why::expired);
        require(!d.at(3, {336, 0}), "old target still visible");
    });
}

void policy_and_truth() {
    test("disabled by default", [] {
        Display d;
        for (Ns i = 1; i <= 5; ++i) {
            const auto c = d.observe(point(i), {i * 100 + 1, 0});
            require(!c.closed && !c.issued && c.withheld == Why::disabled, "unexpected opt-in");
        }
    });
    test("shared policy validation", [] {
        Display d(settings());
        const auto p = prime(d);
        const auto invalid = [&](Policy policy) {
            bool rejected = false;
            try { Display bad(policy); (void)bad; }
            catch (const std::invalid_argument&) { rejected = true; }
            require(rejected, "bad constructor policy");
            require(!permits(p, policy, 3, {310, 0}), "free eligibility accepted an invalid policy");
        };
        auto changed = settings();
        changed.cycle = 1;
        invalid(changed);
        changed = settings();
        changed.max_step = std::numeric_limits<double>::quiet_NaN();
        invalid(changed);
        changed = settings();
        changed.tolerance = changed.ttl;
        invalid(changed);
        changed = settings();
        changed.max_uncertainty = std::numeric_limits<double>::infinity();
        invalid(changed);
    });
    test("corrupt input does not replace truth or score", [] {
        Display d(settings());
        const auto p = prime(d);
        auto x = point(3);
        x.celsius = std::numeric_limits<double>::quiet_NaN();
        const auto bad = d.observe(x, {301, 0});
        require(!bad.closed && !bad.issued && bad.withheld == Why::malformed, "bad sample consumed");
        const auto duplicate = d.observe(point(2), {302, 0});
        require(!duplicate.closed && duplicate.withheld == Why::out_of_order, "duplicate consumed");
        const auto good = d.observe(point(3, 20.125), {310, 0});
        require(good.closed && good.closed->prior.source_sequence == p.source_sequence &&
                good.closed->observed_sequence == 3 && good.closed->observed_ns == 300 &&
                good.closed->residual_c == -0.125 && good.closed->reason == Why::matched,
                "exact negative residual on uncertainty boundary");
        require(!d.at(3, {311, 0}), "truth did not supersede estimate");
    });
    test("gap and cadence", [] {
        Display d(settings());
        prime(d);
        const auto missing = d.observe(point(4), {410, 0});
        unscored(missing.closed, Why::gap);
        require(!missing.issued && missing.withheld == Why::gap, "gap bypassed warm-up");
        require(bool(d.observe(point(5), {510, 0}).issued), "gap recovery failed");
        auto shifted = point(6);
        ++shifted.stamp_ns;
        const auto skipped = d.observe(shifted, {610, 0});
        unscored(skipped.closed, Why::cadence);
        require(!skipped.issued, "off-cadence candidate");
    });
    test("uncertainty and cooldown", [] {
        Display d(settings());
        prime(d);
        const auto miss = d.observe(point(3, 20.5), {310, 0});
        require(miss.closed && miss.closed->reason == Why::exceeded &&
                miss.closed->residual_c == 0.25 && miss.withheld == Why::cooling && !miss.issued,
                "large error did not suppress next estimate");
        d.reset();
        auto unknown = point(1);
        unknown.variance = 0;
        d.observe(unknown, {110, 0});
        require(d.observe(point(2), {210, 0}).withheld == Why::uncertain, "unknown variance trusted");
    });
}

void sessions_and_bounds() {
    test("reset separates identical simulation times", [] {
        Display d(settings());
        const auto old = prime(d);
        unscored(d.reset(), Why::reset);
        require(!d.reset(), "second reset closed the same candidate twice");
        const auto fresh = prime(d);
        require(fresh.session != old.session && !permits(old, d.policy(), 3, {320, 0}) &&
                permits(fresh, d.policy(), 3, {320, 0}), "old session leaked into a new run");
        auto zero = fresh;
        zero.session = 0;
        require(!zero.valid(), "empty session ID");
    });
    test("exhausted session cannot wrap", [] {
        auto policy = settings();
        policy.session = std::numeric_limits<Ns>::max();
        Display d(policy);
        const auto old = prime(d);
        unscored(d.reset(), Why::reset);
        require(!permits(old, d.policy(), 3, {320, 0}) &&
                d.observe(point(1), {110, 0}).withheld == Why::disabled,
                "session ID wrapped or reused");
    });
    test("maximum exact timestamp and sequence", [] {
        constexpr auto end = rove::max_time;
        constexpr auto last = rove::max_sequence;
        Display d(settings());
        d.observe({last - 2, end - 240, 15, 0.0625}, {end - 230, 0});
        const auto hint = d.observe({last - 1, end - 140, 15, 0.0625}, {end - 130, 0});
        require(hint.issued && hint.issued->target_sequence == last &&
                hint.issued->expires_ns == end, "largest valid horizon rejected");
        require(permits(*hint.issued, d.policy(), last, {end - 1, 0}) &&
                !permits(*hint.issued, d.policy(), last, {end - 1, 1}),
                "one nanosecond at the upper bound");
        const auto final = d.observe({last, end - 40, 15, 0.0625}, {end - 1, 0});
        require(final.closed && final.closed->reason == Why::matched &&
                final.closed->residual_c == 0.0 && !final.issued && final.withheld == Why::limit,
                "terminal input lost or future arithmetic wrapped");
    });
    test("overflow and extreme clock uncertainty", [] {
        Display d(settings());
        auto x = point(1);
        x.stamp_ns = rove::max_time - 139;
        const auto c = d.observe(x, {x.stamp_ns + 1, 0});
        require(!c.issued && c.withheld == Why::limit, "one nanosecond beyond range");
        d.reset();
        const auto p = prime(d);
        constexpr auto maximum = std::numeric_limits<Ns>::max();
        require(!permits(p, d.policy(), 3, {maximum, maximum}) &&
                !d.at(3, {maximum, maximum}), "extreme bound admitted");
        unscored(d.expire({322, 0}), Why::clock);
    });
    test("clamped trend and physical range", [] {
        Display d(settings());
        d.observe(point(1, 25.0), {110, 0});
        const auto falling = d.observe(point(2, 20.0), {210, 0});
        require(falling.issued && falling.issued->estimate_c == 19.75, "unclamped negative step");
        d.reset();
        d.observe(point(1, 9998.0), {110, 0});
        const auto unsafe = d.observe(point(2, 10000.0), {210, 0});
        require(!unsafe.issued && unsafe.withheld == Why::limit, "estimate outside physical range");
    });
    test("periodic oracle across history wrap", [] {
        for (const unsigned length : {2u, 3u, 40u, 128u}) {
            auto policy = settings();
            policy.model = Model::seasonal;
            policy.cycle = length;
            Display d(policy);
            const auto truth = [length](Ns seq) {
                return 18.0 + double((seq * 7) % length) / 16.0;
            };
            unsigned issued = 0, matched = 0;
            for (Ns i = 1; i <= 270; ++i) {
                const auto c = d.observe(point(i, truth(i)), {i * 100 + 10, 0});
                if (c.issued) {
                    if (i < length || c.issued->estimate_c != truth(i + 1) ||
                        c.issued->source_sequence != i) throw std::logic_error("wrong seasonal phase");
                    ++issued;
                }
                if (c.closed) {
                    if (c.closed->reason != Why::matched || c.closed->residual_c != 0.0)
                        throw std::logic_error("periodic correction mismatch");
                    ++matched;
                }
            }
            require(issued == 271 - length && matched + 1 == issued, "lost or invented seasonal hint");
        }
    });
}

void isolation() {
    test("reader rejects unknown or malformed extensions", [] {
        Display d(settings());
        const auto good = prime(d);
        PredictionGraph previews;
        const auto node = previews.add_node("/screen");
        const auto topic = previews.advertise(node, "/preview");
        const auto reader = previews.subscribe(node, "/preview", 1, rove::Overflow::reject);
        previews.transition(node, rove::State::active);
        const auto reject = [&](Prediction p) {
            require(!permits(p, d.policy(), 3, {310, 0}) &&
                    previews.publish(topic, p) == rove::Result::invalid && !previews.take(reader),
                    "invalid extension reached a reader");
        };
        auto changed = good;
        ++changed.version;
        reject(changed);
        changed = good;
        ++changed.revision;
        reject(changed);
        changed = good;
        changed.model = static_cast<Model>(99u);
        reject(changed);
        changed = good;
        changed.issued_ns = changed.target_ns;
        reject(changed);
        changed = good;
        changed.estimate_c = std::numeric_limits<double>::infinity();
        reject(changed);
        changed = good;
        changed.uncertainty_c = std::numeric_limits<double>::quiet_NaN();
        reject(changed);
        changed = good;
        ++changed.target_sequence;
        reject(changed);
        require(previews.publish(topic, good) == rove::Result::accepted, "valid retry not deliverable");
    });
    test("a blocked display cannot change the original stream", [] {
        rove::Runtime observations;
        PredictionGraph previews;
        const auto sensor = observations.add_node("/probe");
        const auto out = observations.advertise(sensor, "/temperature");
        const auto input = observations.subscribe(sensor, "/temperature", 1, rove::Overflow::reject);
        observations.transition(sensor, rove::State::active);
        const auto ui = previews.add_node("/screen");
        const auto preview = previews.advertise(ui, "/hint");
        const auto slow = previews.subscribe(ui, "/hint", 1, rove::Overflow::reject);
        previews.transition(ui, rove::State::active);
        Display display(settings());
        for (Ns i = 1; i <= 7; ++i) {
            const auto source = point(i);
            require(observations.publish(out, source) == rove::Result::accepted, "observation blocked");
            const auto seen = observations.take(input);
            require(seen && seen->sequence == i && seen->stamp_ns == i * 100 &&
                    seen->celsius == source.celsius && seen->variance == source.variance,
                    "observation changed");
            const auto change = display.observe(*seen, {i * 100 + 10, 0});
            if (i == 1) continue;
            const auto expected = i == 2 ? rove::Result::accepted : rove::Result::full;
            require(change.issued && previews.publish(preview, *change.issued) == expected,
                    "preview queue pressure not isolated");
        }
        const auto stale = previews.take(slow);
        require(stale && !permits(*stale, display.policy(), 3, {710, 0}),
                "queued stale hint became eligible");
        require(observations.inbox(input).metrics().delivered == 7 &&
                observations.topic(out).rejected == 0 && previews.topic(preview).rejected == 5,
                "accounting crossed streams");
    });
}

} // namespace

int main() {
    clocks();
    policy_and_truth();
    sessions_and_bounds();
    isolation();
    std::cout << "preview review: " << checks << " checks, " << groups
              << " groups, " << failures << " failed\n";
    return failures ? 1 : 0;
}
