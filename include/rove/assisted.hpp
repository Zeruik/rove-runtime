// SPDX-License-Identifier: MIT
#pragma once
#include <rove/visibility.hpp>
#include <tuple>

namespace rove::preview {
// Local one-step dashboard experiment, one owning thread per stream.
enum class Strategy { observations, persistence, velocity, guarded };
struct Hint {
    Ns sequence, stamp_ns; // target
    VisibleObservation source;
    Ns session, issued_ns, expires_ns;
    Strategy strategy;
    double estimate_c, uncertainty_c, confidence;
    unsigned revision = 1;
    auto identity() const {
        return std::make_tuple(session,sequence,stamp_ns,issued_ns,expires_ns,strategy,revision,
            source.sample.sequence,source.sample.stamp_ns,source.sample.celsius,
            source.sample.variance,source.visible_ns,estimate_c,uncertainty_c,confidence);
    }
    bool valid() const noexcept {
        return session && source.sample.valid() && source.sample.variance > 0 &&
            source.sample.sequence < max_sequence && sequence == source.sample.sequence+1 &&
            source.sample.stamp_ns <= source.visible_ns && source.visible_ns <= issued_ns &&
            issued_ns < stamp_ns && stamp_ns < expires_ns && expires_ns <= max_time &&
            strategy >= Strategy::persistence && strategy <= Strategy::guarded &&
            revision == 1 && estimate_c >= -273.15 && estimate_c <= 10000 &&
            uncertainty_c > 0 && std::isfinite(uncertainty_c) && confidence >= 0 && confidence <= 1;
    }
};
struct Decision {
    std::optional<VisibleObservation> observed;
    std::optional<Hint> hint;
    std::optional<Ns> hint_visible_ns;
};
struct Settlement {
    Hint prior;
    Ns hint_visible_ns;
    VisibleObservation actual;
    double residual_c;
};
struct Delivery {
    bool accepted = false;
    std::optional<Settlement> correction;
    std::optional<Hint> issued;
};
class Dashboard {
    Strategy mode_;
    Ns step_, ttl_, epoch_ = 1, clock_ = 0, available_ = 0;
    std::optional<VisibleObservation> latest_;
    std::optional<Hint> pending_;
    bool cancelled_ = false;
    bool advance(Ns now) {
        if (now < clock_ || now > max_time) {
            pending_.reset();
            return false;
        }
        clock_ = now;
        if (pending_ && now >= pending_->expires_ns) pending_.reset();
        return true;
    }
public:
    explicit Dashboard(Strategy mode = Strategy::observations,
                       Ns step = 100000000, Ns ttl = 45000000)
        : mode_(mode), step_(step), ttl_(ttl) {
        if (mode < Strategy::observations || mode > Strategy::guarded ||
            !step || step > 1000000000 || !ttl || ttl > step)
            throw std::invalid_argument("dashboard_policy");
    }
    Ns session() const { return epoch_; }
    void cancel() { cancelled_ = true; pending_.reset(); }
    void reset() {
        if (epoch_ == max_sequence) throw std::overflow_error("session");
        ++epoch_;
        clock_ = 0;
        cancelled_ = false;
        pending_.reset();
        latest_.reset();
    }
    Delivery receive(Ns session, VisibleObservation v) {
        Delivery d;
        const auto& x = v.sample;
        if (session != epoch_) return d;
        if (!advance(v.visible_ns) || !x.valid() || x.stamp_ns > v.visible_ns ||
            (latest_ && (x.sequence <= latest_->sample.sequence ||
                         x.stamp_ns <= latest_->sample.stamp_ns))) {
            pending_.reset();
            return d;
        }
        d.accepted = true;
        auto prev = latest_;
        latest_ = v;
        if (pending_ && available_ != max_time && x.sequence == pending_->sequence && x.stamp_ns == pending_->stamp_ns)
            d.correction = Settlement{*pending_,available_,v,x.celsius-pending_->estimate_c};
        pending_.reset();
        if (cancelled_ || mode_ == Strategy::observations || !prev ||
            x.sequence >= max_sequence || x.stamp_ns > max_time-step_-ttl_ ||
            x.sequence != prev->sample.sequence+1 || x.stamp_ns-prev->sample.stamp_ns != step_ ||
            x.variance == 0 || prev->sample.variance == 0 || v.visible_ns >= x.stamp_ns+step_)
            return d;
        double slope = x.celsius-prev->sample.celsius;
        double scale = std::sqrt(x.variance+prev->sample.variance);
        // Heuristic quality score, not a probability. Penalize the last exact miss.
        const double miss = d.correction ? std::abs(d.correction->residual_c) : 0;
        const double confidence = 1/(1+scale+miss);
        if (mode_ == Strategy::guarded && confidence < 0.7) return d;
        double estimate = x.celsius + (mode_ == Strategy::persistence ? 0 : slope);
        Hint p{x.sequence+1,x.stamp_ns+step_,v,epoch_,v.visible_ns,
               x.stamp_ns+step_+ttl_,mode_,estimate,scale,confidence};
        if (p.valid()) {
            pending_ = d.issued = p;
            available_ = max_time; // not yet delivered on the independent queue
        }
        return d;
    }
    bool deliver(const Hint& h, Ns visible) {
        if (h.session != epoch_ || !pending_ || h.identity() != pending_->identity() ||
            available_ != max_time || !advance(visible) || !pending_) return false;
        // Delivery token only. A copy cannot replace the frozen local estimate.
        if (visible > pending_->stamp_ns) { pending_.reset(); return false; }
        available_ = visible;
        return true;
    }
    Decision view(Ns now, bool opt_in = false) {
        if (!advance(now)) return {};
        Decision d{latest_,{}, {}};
        if (opt_in && pending_ && available_ <= now && now >= pending_->stamp_ns) {
            d.hint = pending_;
            d.hint_visible_ns = available_;
        }
        return d;
    }
};
} // namespace rove::preview
