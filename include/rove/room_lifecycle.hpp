// SPDX-License-Identifier: MIT
#pragma once
#include <array>
#include <stdexcept>
#include <string>

namespace rove::room::v1 {
struct Ticket {
    std::string session;
    unsigned kind, generation, sequence;
};

// Fixed room profile: exactly one named slot per kind. Independent local owner.
class Reader {
    enum class State { active, detached, cancelled, closed };
    enum class Result { empty, pending, confirmed, unknown };
    std::string session_;
    unsigned kind_, generation_ = 1, cursor_ = 0;
    bool receipts_;
    State state_ = State::active;
    std::array<Result, 7> records_{};
    void seal(State next) {
        for (auto& r : records_) if (r == Result::pending) r = Result::unknown;
        state_ = next;
    }
public:
    Reader(const std::string& session, unsigned kind, bool receipts=false)
        : session_(session), kind_(kind), receipts_(receipts) {
        if (session.size()!=32 || session.find_first_not_of("0123456789abcdef")!=std::string::npos
            || (kind!=1 && kind!=2)) throw std::invalid_argument("RSL1 scope");
    }
    Reader(const Reader&) = delete;
    Reader& operator=(const Reader&) = delete;
    bool terminal() const { return state_==State::closed || state_==State::cancelled; }
    unsigned unknown() const {
        unsigned n=0;
        for (auto r: records_) n += r==Result::unknown;
        return n;
    }
    std::string confirm(const Ticket& t) {
        if (!receipts_) return "disabled";
        if (t.session!=session_ || t.kind!=kind_) return "wrong_owner";
        if (t.generation!=generation_) return "stale";
        if (state_!=State::active) return "inactive";
        if (!t.sequence || t.sequence>cursor_) return "not_delivered";
        auto& r=records_[t.sequence];
        if (r==Result::confirmed) return "duplicate";
        if (r!=Result::pending) return "not_delivered";
        r=Result::confirmed;
        return "confirmed";
    }
    bool consume(const Ticket& t, const std::string& tag) {
        if (t.session!=session_ || t.kind!=kind_) return false;
        const unsigned limit=kind_==1 ? 6 : 3;
        if (tag=="reconnect") {
            if (state_!=State::detached || t.sequence!=cursor_ || generation_==~0u ||
                t.generation!=generation_+1) return false;
            ++generation_;
            state_=State::active;
            return true;
        }
        if (state_!=State::active || t.generation!=generation_) return false;
        if (tag=="observation" || tag=="expired" || tag=="gap") {
            if (t.sequence!=cursor_+1 || t.sequence>limit) return false;
            ++cursor_;
            if (tag=="observation" && receipts_) records_[cursor_]=Result::pending;
            return true;
        }
        if (t.sequence!=cursor_) return false;
        if (tag=="detach") seal(State::detached);
        else if (tag=="cancel") seal(State::cancelled);
        else if (tag=="close" && cursor_==limit) seal(State::closed);
        else return false;
        return true;
    }
};
}
