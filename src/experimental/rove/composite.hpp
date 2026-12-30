// SPDX-License-Identifier: MIT
#pragma once
#include <rove/local_graph.hpp>
#include <array>
#include <optional>

namespace rove::composite::v1 {
using Tick = std::uint64_t;
using Key = unsigned;
enum class Kind { temperature, humidity, pair };
enum class State { pending, running, completed, cancelled, obsolete, failed, expired };
enum class Admit { ok, duplicate, invalid, unavailable, full, fallback };
struct Device {
    Kind kind;
    Tick generation = 1;
    bool online = true;
    Tick sequence = 0, stamp_ns = 0, until = 0;
    int value = 0;
};
struct View {
    Tick session, epoch, revision;
    Key temperature, humidity;
    int mc, mrh;
    Tick until;
};
struct Spec {
    Key id;
    Kind kind;
    Tick deadline;
    unsigned memory;
    bool background = false;
    unsigned step = 1; // truncate toward zero to a multiple of this many milli-units
    Key left = 0, right = 0;
};
struct Ticket {
    Tick session, epoch, revision;
    Key id;
    Tick version;
};
struct Value { Kind kind; int mc, mrh; };
struct Work { Ticket ticket; Value value; };
struct Task {
    Spec spec;
    Ticket ticket;
    State state = State::pending;
    Value value{};
};
struct Limits {
    unsigned slots, memory, pending;
    unsigned reserved_slots = 1, reserved_memory = 1;
};

// Serialized synthetic event loop. IDs are never recycled in a session.
class Graph {
    std::array<std::optional<Device>, 9> devices{};
    std::array<std::optional<Task>, 17> jobs{};
    Limits cap;
    Tick session, epoch = 0, revision = 0, now = 0;
    Key temp = 0, humid = 0;
    unsigned slots = 0, memory = 0;

    static void bump(Tick& n) {
        if (n == max_sequence) throw std::overflow_error("end session");
        ++n;
    }
    static bool live(State s) {
        return s == State::pending || s == State::running || s == State::completed;
    }
    void stop(Task& t, State s) {
        if (t.state == State::running) {
            --slots;
            memory -= t.spec.memory;
        }
        t.state = s;
    }
    void invalidate(bool topology) {
        if (topology) bump(epoch);
        bump(revision);
        for (auto& j : jobs) if (j && live(j->state)) stop(*j, State::obsolete);
    }
    void downstream(Key id) {
        for (auto& j : jobs) if (j && live(j->state) &&
            (j->spec.left == id || j->spec.right == id)) stop(*j, State::obsolete);
    }
    bool parent(Key id, Kind kind) const {
        const auto* p = task(id);
        return p && p->spec.kind == kind && live(p->state);
    }
    bool fits(const Spec& s, unsigned used, unsigned bytes) const {
        const unsigned n = cap.slots - (s.background ? cap.reserved_slots : 0);
        const unsigned m = cap.memory - (s.background ? cap.reserved_memory : 0);
        return used < n && bytes <= m && s.memory <= m - bytes;
    }
    static bool same(const Ticket& a, const Ticket& b) {
        return a.id == b.id && a.version == b.version && a.session == b.session &&
               a.epoch == b.epoch && a.revision == b.revision;
    }
public:
    explicit Graph(Tick identity, Limits limits) : cap(limits), session(identity) {
        if (!identity || !cap.slots || !cap.memory || !cap.pending ||
            cap.reserved_slots > cap.slots || cap.reserved_memory > cap.memory)
            throw std::invalid_argument("session or limits");
    }
    Graph(const Graph&) = delete;
    Graph& operator=(const Graph&) = delete;
    const Device* device(Key id) const {
        return id < devices.size() && devices[id] ? &*devices[id] : nullptr;
    }
    std::optional<Device> sample(Key id) const {
        const auto* d = device(id);
        if (!d || !d->online || now >= d->until) return {};
        return *d;
    }
    const Task* task(Key id) const {
        return id < jobs.size() && jobs[id] ? &*jobs[id] : nullptr;
    }
    unsigned used_slots() const { return slots; }
    unsigned used_memory() const { return memory; }
    Tick topology() const { return epoch; }
    bool add(Key id, Kind kind) {
        if (!id || id >= devices.size() || device(id) ||
            (kind != Kind::temperature && kind != Kind::humidity)) return false;
        devices[id] = Device{kind};
        return true;
    }
    bool connect(Key id, Tick generation, bool online) {
        const auto* d = device(id);
        if (!d || d->generation != generation || d->online == online) return false;
        auto& item = *devices[id];
        bump(item.generation);
        item.online = online;
        item.sequence = item.stamp_ns = item.until = 0;
        item.value = 0;
        if (id == temp || id == humid) invalidate(true);
        return true;
    }
    // Compare-and-set. (0,0) dissolves the composite without touching the sources.
    bool bind(Tick expected, Key a, Key b) {
        if (epoch != expected || (a == temp && b == humid)) return false;
        if ((a || b) && (!device(a) || !device(b) || !device(a)->online || !device(b)->online ||
            device(a)->kind != Kind::temperature || device(b)->kind != Kind::humidity)) return false;
        invalidate(true);
        temp = a;
        humid = b;
        return true;
    }
    template<unsigned K>
    bool ingest(Key id, Tick generation, graph::v1::Scalar<K> sample, Tick until) {
        static_assert(K == 1 || K == 2);
        auto* d = device(id);
        if (!d || !d->online || d->generation != generation || !sample.valid() ||
            d->kind != (K == 1 ? Kind::temperature : Kind::humidity) ||
            sample.sequence <= d->sequence || sample.stamp_ns > now || until <= now ||
            until > max_time) return false;
        auto& source = *devices[id];
        source.sequence = sample.sequence;
        source.stamp_ns = sample.stamp_ns;
        source.until = until;
        source.value = sample.value;
        if (id == temp || id == humid) invalidate(false);
        return true;
    }
    std::optional<View> view() const {
        if (!temp) return {};
        const auto& a = *devices[temp];
        const auto& b = *devices[humid];
        const auto end = std::min(a.until, b.until);
        if (!a.online || !b.online || now >= end) return {};
        return View{session, epoch, revision, temp, humid, a.value, b.value, end};
    }
    bool advance(Tick tick) {
        if (tick < now || tick > max_time) return false;
        const auto previous = view();
        now = tick;
        if (previous && !view()) invalidate(false);
        // Direct deadlines win over dependency loss at the same sampled tick.
        for (auto& j : jobs) if (j && live(j->state) && now >= j->spec.deadline)
            stop(*j, State::expired);
        for (auto& j : jobs) if (j && live(j->state) && j->spec.kind == Kind::pair &&
            (!parent(j->spec.left, Kind::temperature) || !parent(j->spec.right, Kind::humidity)))
            stop(*j, State::obsolete);
        return true;
    }
    Admit submit(const View& selected, Spec s) {
        auto current = view();
        if (!current || selected.session != session || selected.epoch != epoch ||
            selected.revision != revision) return Admit::unavailable;
        if (!s.id || s.id >= jobs.size() || !s.memory || s.deadline <= now ||
            s.deadline > max_time || !s.step || s.step > 100000) return Admit::invalid;
        if (task(s.id)) return Admit::duplicate;
        if (s.kind == Kind::pair) {
            if (s.step != 1 || !parent(s.left, Kind::temperature) ||
                !parent(s.right, Kind::humidity)) return Admit::invalid;
        } else if ((s.kind != Kind::temperature && s.kind != Kind::humidity) ||
                   s.left || s.right) return Admit::invalid;
        if (!fits(s,0,0)) return Admit::fallback;
        unsigned pending = 0;
        for (const auto& j : jobs) if (j && j->state == State::pending) ++pending;
        if (pending >= cap.pending || (s.background && pending + 1 >= cap.pending))
            return Admit::full;
        jobs[s.id] = Task{s, {session, epoch, revision, s.id, 1}};
        return Admit::ok;
    }
    bool cancel(Ticket t) {
        if (!task(t.id)) return false;
        auto& j = *jobs[t.id];
        if (!same(j.ticket, t) || (j.state != State::running && j.state != State::pending))
            return false;
        stop(j, State::cancelled);
        downstream(t.id);
        return true;
    }
    // Editing a scalar invalidates existing consumers. A new pair needs a fresh ID.
    bool edit(Ticket t, unsigned step) {
        if (!task(t.id) || !step || step > 100000) return false;
        auto& j = *jobs[t.id];
        if (!same(j.ticket,t) || !live(j.state) || j.spec.kind == Kind::pair ||
            step == j.spec.step) return false;
        if (j.state != State::pending) {
            unsigned queued = 0;
            for (const auto& q : jobs) if (q && q->state == State::pending) ++queued;
            if (queued + unsigned(j.spec.background) >= cap.pending) return false;
        }
        bump(j.ticket.version);
        stop(j, State::pending);
        downstream(t.id);
        j.spec.step = step;
        j.value = {};
        return true;
    }
    std::optional<Work> start() {
        auto v = view();
        if (!v) return {};
        for (bool bg : {false,true}) for (auto& entry : jobs) {
            if (!entry || entry->state != State::pending) continue;
            auto& j = *entry;
            const auto& s = j.spec;
            if (s.background != bg || !fits(s,slots,memory)) continue;
            Value val{s.kind,0,0};
            const int unit = static_cast<int>(s.step);
            if (s.kind == Kind::pair) {
                auto a = result(s.left), b = result(s.right);
                if (!a || !b) continue;
                val.mc = a->mc;
                val.mrh = b->mrh;
            } else if (s.kind == Kind::temperature) val.mc = v->mc / unit * unit;
            else val.mrh = v->mrh / unit * unit;
            j.value = val;
            j.state = State::running;
            ++slots;
            memory += s.memory;
            return Work{j.ticket, val};
        }
        return {};
    }
    bool finish(Work w, bool success = true) {
        if (!task(w.ticket.id)) return false;
        auto& j = *jobs[w.ticket.id];
        if (j.state != State::running || !same(j.ticket,w.ticket)) return false;
        if (success && (j.value.kind != w.value.kind || j.value.mc != w.value.mc ||
                        j.value.mrh != w.value.mrh)) return false;
        stop(j, success ? State::completed : State::failed);
        if (!success) downstream(w.ticket.id);
        return true;
    }
    std::optional<Value> result(Key id) const {
        auto j = task(id);
        if (!j || j->state != State::completed) return {};
        return j->value;
    }
};
} // namespace rove::composite::v1
