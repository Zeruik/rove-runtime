// SPDX-License-Identifier: MIT
#pragma once
#include <rove/runtime.hpp>

// Experimental local visualization only. No wire conversion or device operations.
// Feed this consumer copies of already delivered observations on one owner thread.
namespace rove::preview {
using Ns = std::uint64_t;
constexpr unsigned extension_version = 1;
constexpr unsigned model_version = 1;
enum class Model : unsigned { disabled = 0, trend = 1, seasonal = 2 };
enum class Why : unsigned {
    none, disabled, warming, malformed, out_of_order, gap, cadence,
    clock, stale, limit, uncertain, cooling, expired, reset, matched, exceeded
};
struct Policy {
    Model model = Model::disabled;
    Ns step = 100000000, ttl = 45000000, tolerance = 5000000;
    std::size_t cycle = 40;
    double max_uncertainty = 0.4;
    double max_step = 0.25;
    Ns session = 1;
};
inline bool valid_policy(const Policy& p) noexcept {
    return (p.model == Model::disabled || p.model == Model::trend || p.model == Model::seasonal) &&
           p.step && p.step <= 60000000000ULL && p.ttl && p.ttl <= p.step &&
           p.tolerance < p.ttl && p.cycle >= 2 && p.cycle <= 128 && p.session &&
           std::isfinite(p.max_uncertainty) && p.max_uncertainty > 0 && p.max_uncertainty <= 10000 &&
           std::isfinite(p.max_step) && p.max_step > 0 && p.max_step <= 10000;
}

struct Prediction {
    unsigned version = extension_version, revision = model_version;
    Model model = Model::disabled;
    Ns source_sequence = 0, source_ns = 0, issued_ns = 0;
    Ns target_sequence = 0, target_ns = 0, expires_ns = 0;
    double estimate_c = 0, uncertainty_c = 0;
    Ns session = 1;
    Ns source_visible_ns = 0, subscriber_visible_ns = 0;
    bool valid() const noexcept {
        return session && version == extension_version && revision == model_version &&
               (model == Model::trend || model == Model::seasonal) &&
               source_sequence && source_sequence < max_sequence &&
               target_sequence == source_sequence+1 && source_ns <= source_visible_ns &&
               source_visible_ns <= issued_ns && issued_ns <= subscriber_visible_ns &&
               subscriber_visible_ns < expires_ns &&
               issued_ns < target_ns && target_ns < expires_ns && expires_ns <= max_time &&
               std::isfinite(estimate_c) && estimate_c >= -273.15 && estimate_c <= 10000 &&
               std::isfinite(uncertainty_c) && uncertainty_c > 0 && uncertainty_c <= 10000;
    }
};

struct Correction {
    Prediction prior;
    Ns observed_sequence = 0, observed_ns = 0;
    Why reason = Why::none;
    std::optional<double> residual_c; // actual minus estimate, exact match only
};

struct Change {
    std::optional<Correction> closed;
    std::optional<Prediction> issued;
    Why withheld = Why::none;
};

// Clock uncertainty is a two-sided bound on the receiver's time in the
// simulation epoch. Unknown timing is never treated as zero uncertainty.
struct Time {
    Ns now_ns;
    Ns error_ns;
};

inline bool permits(const Prediction& p, const Policy& policy, Ns target, Time t) noexcept {
    if (!valid_policy(policy) || !p.valid() || p.session != policy.session ||
        p.model != policy.model || target != p.target_sequence ||
        p.target_ns - p.source_ns != policy.step || p.expires_ns - p.target_ns != policy.ttl ||
        !std::isfinite(policy.max_uncertainty) || p.uncertainty_c > policy.max_uncertainty ||
        t.error_ns > policy.tolerance || t.now_ns < p.target_ns || t.now_ns >= p.expires_ns)
        return false;
    return t.now_ns >= p.subscriber_visible_ns && t.now_ns - p.subscriber_visible_ns >= t.error_ns &&
           t.now_ns - p.target_ns >= t.error_ns && p.expires_ns - t.now_ns > t.error_ns;
}

class Display {
    Policy policy_;
    std::array<Temperature,128> history_{};
    std::size_t count_ = 0, cursor_ = 0;
    Ns last_seq_ = 0, last_ns_ = 0, watermark_ = 0;
    Why terminal_ = Why::none;
    std::optional<Prediction> pending_;
    unsigned cooldown_ = 0;
    double recent_error_ = 0;
    const Temperature& ago(std::size_t n) const noexcept {
        return history_[(cursor_ + history_.size() - n) % history_.size()];
    }
    void forget() noexcept {
        count_ = cursor_ = cooldown_ = 0;
        recent_error_ = 0;
    }
    void push(const Temperature& v) noexcept {
        history_[cursor_] = v;
        cursor_ = (cursor_+1) % history_.size();
        count_ = std::min(count_+1, history_.size());
    }
    std::optional<Correction> close(Why reason, const Temperature* v = nullptr) noexcept {
        if (!pending_) return {};
        Correction c{*pending_,v ? v->sequence : 0,v ? v->stamp_ns : 0,reason,{}};
        pending_.reset();
        terminal_ = Why::none;
        if (reason == Why::matched && v) {
            c.residual_c = v->celsius - c.prior.estimate_c;
            const auto err = std::abs(*c.residual_c);
            recent_error_ = std::max(recent_error_,err);
            if (err > c.prior.uncertainty_c) {
                c.reason = Why::exceeded;
                cooldown_ = 2;
            }
        }
        return c;
    }
    void evaluate(Time t) noexcept {
        if (t.now_ns < watermark_ || t.error_ns > policy_.tolerance || t.now_ns > max_time) {
            if (pending_ && terminal_ == Why::none) terminal_ = Why::clock;
            forget();
            return;
        }
        watermark_ = t.now_ns;
        if (pending_ && terminal_ == Why::none &&
            (t.now_ns >= pending_->expires_ns || pending_->expires_ns - t.now_ns <= t.error_ns))
            terminal_ = Why::expired;
    }
public:
    explicit Display(Policy p = {}) : policy_(p) {
        if (!valid_policy(p)) throw std::invalid_argument("preview_policy");
    }
    const Policy& policy() const noexcept { return policy_; }
    // Render time is monotonic within one session. A terminal hint is never
    // returned, but its reason remains available to expire() or observe().
    std::optional<Prediction> at(Ns target_sequence, Time t) noexcept {
        evaluate(t);
        if (!pending_ || terminal_ != Why::none ||
            !permits(*pending_,policy_,target_sequence,t)) return {};
        return pending_;
    }
    std::optional<Correction> expire(Time t) noexcept {
        evaluate(t);
        if (terminal_ != Why::none) return close(terminal_);
        return {};
    }
    std::optional<Correction> reset() noexcept {
        forget();
        watermark_ = last_seq_ = last_ns_ = 0;
        if (policy_.session == std::numeric_limits<Ns>::max()) policy_.model = Model::disabled;
        else ++policy_.session;
        return close(terminal_ == Why::none ? Why::reset : terminal_);
    }
    Change observe(const Temperature& x, Time received) noexcept {
        Change result{};
        if (policy_.model == Model::disabled) return {{},{},Why::disabled};
        if (!x.valid() || (last_seq_ && (x.sequence <= last_seq_ || x.stamp_ns <= last_ns_))) {
            // Arrival time is independent of a corrupt payload. A credible
            // receiver tick can still retire an earlier prediction.
            if (received.now_ns >= watermark_ && received.now_ns <= max_time &&
                received.error_ns <= policy_.tolerance) evaluate(received);
            return {{},{},x.valid() ? Why::out_of_order : Why::malformed};
        }
        const auto now = received.now_ns, bound = received.error_ns;
        const bool gap = last_seq_ && x.sequence != last_seq_ + 1;
        const bool drift = last_seq_ && !gap && x.stamp_ns - last_ns_ != policy_.step;
        const bool bad_clock = bound > policy_.tolerance || now > max_time ||
            now < watermark_ || now < x.stamp_ns || now - x.stamp_ns < bound;
        recent_error_ *= 0.5;
        if (bad_clock) {
            result.closed = close(terminal_ == Why::none ? Why::clock : terminal_,&x);
            result.withheld = Why::clock;
            forget();
            return result;
        }
        if (terminal_ != Why::none) result.closed = close(terminal_,&x);
        if (gap || drift) {
            result.withheld = gap ? Why::gap : Why::cadence;
            if (pending_) result.closed = close(result.withheld,&x);
            forget();
        } else if (pending_) {
            const auto& p = *pending_;
            if (now >= p.expires_ns || p.expires_ns - now <= bound)
                result.closed = close(Why::expired,&x);
            else if (p.target_sequence == x.sequence && p.target_ns == x.stamp_ns)
                result.closed = close(Why::matched,&x);
            else
                result.closed = close(Why::cadence,&x);
        }
        last_seq_ = x.sequence;
        last_ns_ = x.stamp_ns;
        watermark_ = now;
        auto decline = [&result](Why reason) {
            result.withheld = reason;
            return result;
        };
        if (x.sequence >= max_sequence || max_time - x.stamp_ns < policy_.step + policy_.ttl)
            return decline(Why::limit);
        const Ns target = x.stamp_ns + policy_.step;
        if (now >= target || target - now <= bound) {
            forget();
            return decline(Why::stale);
        }
        push(x);
        if (gap || drift) return result;
        if (cooldown_) {
            --cooldown_;
            return decline(Why::cooling);
        }
        if (count_ < (policy_.model == Model::trend ? 2u : policy_.cycle))
            return decline(Why::warming);
        // A zero source variance means unknown. Do not claim an error scale for it.
        if (x.variance == 0) return decline(Why::uncertain);
        const auto& reference = ago(policy_.model == Model::trend ? 2 : policy_.cycle);
        if (reference.variance == 0) return decline(Why::uncertain);
        const double estimate = policy_.model == Model::trend
            ? x.celsius + std::clamp(x.celsius-reference.celsius,-policy_.max_step,policy_.max_step)
            : reference.celsius;
        const double uncertainty = std::max({0.05, std::sqrt(x.variance),
                                             std::sqrt(reference.variance), recent_error_*1.5});
        if (uncertainty > policy_.max_uncertainty) return decline(Why::uncertain);
        Prediction p{extension_version,model_version,policy_.model,x.sequence,x.stamp_ns,
                     now,x.sequence+1,target,target+policy_.ttl,estimate,uncertainty,policy_.session,now,now};
        if (!p.valid()) return decline(Why::limit);
        result.issued = pending_ = p;
        return result;
    }
};

struct PredictionTraits {
    static bool valid(const Prediction& p) noexcept { return p.valid(); }
    static Ns sequence(const Prediction& p) noexcept { return p.target_sequence; }
    static Ns stamp_ns(const Prediction& p) noexcept { return p.target_ns; }
};
using PredictionGraph = TypedRuntime<Prediction, PredictionTraits>;
static_assert(!std::is_convertible_v<Prediction, Temperature>, "estimates must remain separate");
} // namespace rove::preview
