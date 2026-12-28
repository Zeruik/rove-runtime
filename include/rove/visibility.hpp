// SPDX-License-Identifier: MIT
#pragma once
#include <rove/prediction.hpp>
namespace rove::preview {
// A causal receiver. Advance only with an actual subscriber delivery.
// The decision is frozen at issue. Later arrivals can change the ordinary
// dashboard without retroactively changing the forecast or its score.
struct VisibleObservation {
    Temperature sample;
    Ns visible_ns;
};
struct Persistence {
    VisibleObservation source;
    Ns session, issued_ns, subscriber_visible_ns, target_ns, expires_ns;
    double uncertainty_c;
    unsigned revision = model_version;
};
struct Resolution {
    Persistence estimate;
    VisibleObservation actual;
    double residual_c;
};
class Timeline {
    Ns watermark_ = 0, session_ = 1;
    std::optional<VisibleObservation> latest_;
    std::optional<Persistence> pending_;
    bool advance(Ns t) noexcept {
        if (t < watermark_ || t > max_time) {
            pending_.reset();
            return false;
        }
        watermark_ = t;
        if (pending_ && t >= pending_->expires_ns) pending_.reset();
        return true;
    }
public:
    const std::optional<VisibleObservation>& latest() const noexcept { return latest_; }
    bool receive(VisibleObservation v, std::optional<Resolution>& correction) noexcept {
        correction.reset();
        if (!advance(v.visible_ns) || !v.sample.valid() || v.sample.stamp_ns > v.visible_ns ||
            (latest_ && (v.sample.sequence <= latest_->sample.sequence ||
                         v.sample.stamp_ns <= latest_->sample.stamp_ns))) return false;
        latest_ = v;
        if (pending_ && v.sample.stamp_ns >= pending_->target_ns) {
            if (v.sample.stamp_ns == pending_->target_ns)
                correction = Resolution{*pending_,v,v.sample.celsius-pending_->source.sample.celsius};
            pending_.reset();
        }
        return true;
    }
    std::optional<Persistence> issue(Ns now, Ns visible, Ns target, Ns expiry) noexcept {
        if (!advance(now) || !latest_ || pending_ || now > visible || now >= target ||
            visible >= expiry || target >= expiry || expiry > max_time ||
            expiry - latest_->sample.stamp_ns > 1000000000ULL ||
            latest_->sample.variance == 0) return {};
        pending_ = Persistence{*latest_,session_,now,visible,target,expiry,
                               std::max(0.05,std::sqrt(latest_->sample.variance))};
        return pending_;
    }
    std::optional<Persistence> render(Ns now, bool opted_in = false) noexcept {
        if (!advance(now) || !opted_in || !pending_ ||
            now < pending_->target_ns || now < pending_->subscriber_visible_ns) return {};
        return pending_;
    }
    void reset() {
        if (session_ == max_sequence) throw std::overflow_error("session");
        ++session_;
        watermark_ = 0;
        latest_.reset();
        pending_.reset();
    }
};
} // namespace rove::preview
