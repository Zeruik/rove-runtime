// SPDX-License-Identifier: MIT
// Rove Result History | TechABJ | zeruik@qq.com
// Standalone C++17 source lesson. Only fixed synthetic ASCII inputs.
// Build: g++ -std=c++17 -O2 rove_history.cpp -o rove-history
#include <algorithm>
#include <array>
#include <charconv>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <streambuf>
#include <string>
#include <string_view>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

// --- text_result ---
namespace rove::text_result::v1 {
using Tick=std::uint64_t;
struct Id { Tick session,serial; };
struct Record {
    Id id;
    Tick epoch,produced,until;
    unsigned contract,count;
    std::array<Tick,5> versions; // index + 1 = source ID, zero = excluded
};
struct Reply { const char* status; std::optional<Record> copy{}; };

// One serialized local session. Only these immutable synthetic documents exist.
class Store {
    static constexpr std::array<std::string_view,5> text{"red fox","owl","sky blue","one two","ink"};
    struct Source { Tick version=0,until=0; };
    std::array<Source,5> inputs{};
    std::array<Record,6> log{};
    Tick session,now=0,epoch=1;
    unsigned mask=7,contract=1,used=0;
    bool includes(unsigned i) const { return mask & (1u<<i); }
    enum class State { current,stale,expired };
    State state(const Record& r) const {
        if (r.epoch!=epoch || r.contract!=contract) return State::stale;
        for (unsigned i=0;i<inputs.size();++i)
            if (r.versions[i]!=(includes(i)?inputs[i].version:0)) return State::stale;
        return now>=r.until ? State::expired : State::current;
    }
    const Record* find(Id id) const {
        return id.session==session && id.serial && id.serial<=used ? &log[id.serial-1] : nullptr;
    }
public:
    explicit Store(Tick s):session(s) { if (!s) throw std::invalid_argument("session"); }
    Store(const Store&)=delete;
    Store& operator=(const Store&)=delete;
    unsigned retained() const {return used;}
    bool advance(Tick t) {
        if (t<now) return false;
        now=t;
        return true;
    }
    bool put(unsigned id,Tick version,Tick until) {
        if (!id || id>inputs.size() || until<=now || version<=inputs[id-1].version) return false;
        inputs[id-1]={version,until};
        return true;
    }
    bool select(unsigned set,unsigned api) {
        if (!set || set>=32 || (api!=1 && api!=2)) return false;
        if (set==mask && api==contract) return true;
        if (epoch==UINT64_MAX) return false;
        ++epoch;
        mask=set;
        contract=api;
        return true;
    }
    Reply read(Id id) const {
        auto r=find(id);
        if (!r) return {"unknown"};
        auto s=state(*r);
        if (s==State::stale) return {"stale"};
        if (s==State::expired) return {"expired"};
        return {"current",*r};
    }
    Reply history(Id id,bool allowed) const {
        if (!allowed) return {"denied"};
        auto r=find(id);
        if (!r) return {"unknown"};
        auto s=state(*r);
        return {s==State::stale?"history-stale":s==State::expired?"history-expired":"history-current",*r};
    }
    Reply compute() {
        // Monotonic versions and non-reusable epochs mean only the last row can hit.
        if (used && state(log[used-1])==State::current) return {"hit",log[used-1]};
        Record r{{session,used+1},epoch,now,UINT64_MAX,contract,0,{}};
        for (unsigned i=0;i<inputs.size();++i) if (includes(i)) {
            if (!inputs[i].version) return {"unknown"};
            r.versions[i]=inputs[i].version;
            if (inputs[i].until<r.until) r.until=inputs[i].until;
        }
        if (now>=r.until) return {"expired"};
        if (used==log.size()) return {"full"};
        for (unsigned i=0;i<text.size();++i) if (includes(i)) {
            if (contract==2) r.count+=text[i].size();
            else {
                bool space=true;
                for (char ch:text[i]) {
                    if (space && ch!=' ') ++r.count;
                    space=ch==' ';
                }
            }
        }
        log[used++]=r;
        return {"created",r};
    }
};
}

// --- text_snapshot ---
namespace rove::text_result::v1::snapshot {
using Bytes=std::array<unsigned char,120>;
struct Image { Tick clock, captured; Record r; };

inline std::uint32_t checksum(const Bytes& b) {
    std::uint32_t v=0xffffffffu;
    for (unsigned i=0;i<116;++i) {
        v^=b[i];
        for (int bit=0;bit<8;++bit) v=(v>>1)^((v&1)?0xedb88320u:0u);
    }
    return ~v;
}
inline Bytes encode(const Image& x) {
    Bytes b{'R','T','S','1'};
    unsigned p=4;
    auto put=[&](Tick v,unsigned n=8){
        while(n--){ b[p++]=static_cast<unsigned char>(v); v>>=8; }
    };
    const auto& r=x.r;
    put(x.clock); put(x.captured); put(r.id.session); put(r.id.serial);
    put(r.epoch); put(r.produced); put(r.until); put(r.contract); put(r.count);
    for(auto v:r.versions) put(v);
    put(checksum(b),4);
    return b;
}
struct Evidence {
    Tick clock,now,epoch,api,mask;
    std::array<Tick,5> versions,deadlines;
};
class Archive {
    std::optional<Image> saved;
public:
    // One immutable historical identity per slot. Failed imports never replace it.
    const char* restore(std::istream& in,Id wanted) {
        Bytes b{};
        if(!in.read(reinterpret_cast<char*>(b.data()),b.size())) return "short";
        if(in.peek()!=std::char_traits<char>::eof()) return "extra";
        if(in.bad() || !in.eof()) return "io";
        if(std::string_view(reinterpret_cast<char*>(b.data()),4)!="RTS1") return "format";
        unsigned p=4;
        auto get=[&](unsigned n=8){
            Tick v=0;
            for(unsigned i=0;i<n;++i) v|=Tick(b[p++])<<(8*i);
            return v;
        };
        Image x{};
        auto& r=x.r;
        x.clock=get(); x.captured=get(); r.id={get(),get()};
        r.epoch=get(); r.produced=get(); r.until=get();
        const Tick api=get(), count=get();
        for(auto& v:r.versions) v=get();
        if(get(4)!=checksum(b)) return "damage";
        if(!r.id.session || !r.id.serial || r.id.serial>6 ||
           r.id.session!=wanted.session || r.id.serial!=wanted.serial) return "origin";
        if(!x.clock || !r.epoch || r.produced>x.captured || r.produced>=r.until) return "time";
        if(api!=1 && api!=2) return "contract";
        // Exact sizes of the five immutable ASCII fixtures, no task replay.
        constexpr unsigned sizes[2][5]={{2,1,2,2,1},{7,3,8,7,3}};
        for(unsigned i=0;i<5;++i) if(r.versions[i]) r.count+=sizes[api-1][i];
        if(!r.count) return "empty";
        if(count!=r.count) return "count";
        r.contract=static_cast<unsigned>(api);
        if(saved && encode(*saved)!=b) return "conflict";
        saved=x;
        return "loaded";
    }
    Reply history(bool allowed) const {
        if(!allowed) return {"denied"};
        return saved?Reply{"history",saved->r}:Reply{"unknown"};
    }
    Reply current(const Evidence& e) const {
        if(!saved || !e.epoch || !e.api || !e.mask || e.mask>31 ||
           e.clock!=saved->clock || e.now<saved->captured) return {"unknown"};
        const auto& r=saved->r;
        if(e.epoch!=r.epoch || e.api!=r.contract) return {"stale"};
        Tick end=r.until;
        for(unsigned i=0;i<5;++i) {
            if(bool(e.mask&(1u<<i))!=bool(r.versions[i])) return {"stale"};
            if(!r.versions[i]) continue;
            if(!e.versions[i] || !e.deadlines[i]) return {"unknown"};
            if(e.versions[i]!=r.versions[i]) return {"stale"};
            if(e.deadlines[i]<end) end=e.deadlines[i];
        }
        return e.now>=end?Reply{"expired"}:Reply{"revalidated",r};
    }
};
}

// --- text_index ---
namespace rove::text_result::v1::index {
constexpr unsigned capacity=3;
constexpr unsigned header=24, row_size=120, overhead=header+4;
constexpr unsigned maximum=overhead+capacity*row_size;
static_assert(row_size==snapshot::Bytes{}.size());
using Frame=std::array<unsigned char,maximum>;

// A separately selected latest view. No trust is established by a checksum.
struct Head { Tick stream,revision; std::uint32_t crc; };

namespace detail {
inline Tick number(const unsigned char* p,unsigned size=8) {
    Tick n=0;
    for(unsigned i=0;i<size;++i) n|=Tick(p[i])<<(i*8);
    return n;
}
inline void store(unsigned char* p,Tick n,unsigned size=8) {
    for(unsigned i=0;i<size;++i) { p[i]=static_cast<unsigned char>(n); n>>=8; }
}
inline std::uint32_t crc(const unsigned char* p,unsigned n) {
    std::uint32_t c=0xffffffffu;
    for(unsigned i=0;i<n;++i) {
        c^=p[i];
        for(unsigned bit=0;bit<8;++bit) c=(c>>1)^((c&1)?0xedb88320u:0u);
    }
    return ~c;
}
inline bool same(Id a,Id b) { return a.session==b.session && a.serial==b.serial; }

// Bounded adapter to the original RTS1 parser, no document or path input.
struct RowStream : std::streambuf {
    explicit RowStream(snapshot::Bytes& raw) {
        auto start=reinterpret_cast<char*>(raw.data());
        setg(start,start,start+raw.size());
    }
};

struct Slot {
    Id key{};
    Tick clock=0,captured=0;
    snapshot::Archive archive;
    // Per-result guard state survives an identical or extending restore.
    Tick seen=0,ceiling=UINT64_MAX;
    bool obsolete=false;

    Record record() const { return archive.history(true).copy.value(); }
    snapshot::Bytes bytes() const { return snapshot::encode({clock,captured,record()}); }
    bool decode(const unsigned char* p) {
        snapshot::Bytes raw{};
        std::copy_n(p,raw.size(),raw.begin());
        RowStream buf(raw);
        std::istream in(&buf);
        key={number(p+20),number(p+28)};
        clock=number(p+4);
        seen=captured=number(p+12);
        return std::string_view(archive.restore(in,key))=="loaded";
    }
    // All rows of one Store are listed in increasing creation order.
    bool follows(const Slot& previous) const {
        if(previous.key.session!=key.session) return true;
        const auto a=previous.record(), b=record();
        if(key.serial<=previous.key.serial || clock!=previous.clock ||
           captured<previous.captured || b.epoch<a.epoch || b.produced<a.produced) return false;
        for(unsigned i=0;i<a.versions.size();++i) {
            if(b.versions[i] && b.versions[i]<a.versions[i]) return false;
            if(a.epoch==b.epoch && bool(a.versions[i])!=bool(b.versions[i])) return false;
        }
        return b.epoch!=a.epoch || (a.contract==b.contract && a.versions!=b.versions);
    }
};
} // namespace detail

// One owner, serialized calls, one explicitly selected stream. No durable witness.
class HistoryIndex {
    const Tick stream,minimum;
    Head required{};
    std::array<detail::Slot,capacity> rows{};
    Tick revision=0;
    unsigned used=0,withdrawn=0;
    bool readable=false;

    unsigned find(Id id) const {
        for(unsigned i=0;i<used;++i) if(detail::same(rows[i].key,id)) return i;
        return used;
    }
public:
    explicit HistoryIndex(Tick id,Tick floor=1):stream(id),minimum(floor) {
        if(!id) throw std::invalid_argument("stream");
    }
    HistoryIndex(const HistoryIndex&)=delete;
    HistoryIndex& operator=(const HistoryIndex&)=delete;
    unsigned size() const {return used;}
    Tick generation() const {return revision;}

    const char* restore(Head latest,const Frame& wire,std::size_t n) {
        // Fail closed. A later caller declaration supersedes previous permission
        // even when the corresponding file is missing or damaged.
        readable=false;
        if(!latest.stream || !latest.revision) return "no-head";
        if(latest.stream!=stream) return "wrong-stream";
        if(!minimum) return "no-floor";
        if(latest.revision<minimum) return "below-floor";
        if(latest.revision<required.revision) return "head-regression";
        if(latest.revision==required.revision && latest.crc!=required.crc) return "fork";
        required=latest;
        if(!n) return "missing";
        if(n<overhead) return "short";
        if(n>maximum) return "capacity";
        const auto p=wire.data();
        if(std::string_view(reinterpret_cast<const char*>(p),4)!="RTI1") return "format";
        const unsigned count=p[4],mask=p[5];
        if(!count || count>capacity) return "capacity";
        if(p[6] || p[7] || (mask>>count)) return "flags";
        if(n!=overhead+count*row_size) return "length";
        if(detail::number(p+8)!=stream || detail::number(p+16)!=latest.revision) return "identity";
        const auto crc=detail::crc(p,static_cast<unsigned>(n)-4);
        if(crc!=detail::number(p+n-4,4)) return "damage";
        if(crc!=latest.crc) return "pin";
        if(count<used) return "shrink";
        if(withdrawn & ~mask) return "resurrection";
        const bool repeated=revision==latest.revision;
        if(repeated && (count!=used || mask!=withdrawn)) return "fork";

        auto next=rows;
        for(unsigned i=0;i<count;++i) {
            const auto src=p+header+i*row_size;
            if(i<used) {
                const auto prior=rows[i].bytes();
                if(!std::equal(prior.begin(),prior.end(),src)) return "rewrite";
                continue;
            }
            if(!next[i].decode(src)) return "invalid-row";
            for(unsigned j=0;j<i;++j) {
                if(detail::same(next[i].key,next[j].key)) return "duplicate-id";
                if(!next[i].follows(next[j])) return "order";
            }
        }
        rows=next;
        used=count;
        withdrawn=mask;
        revision=latest.revision;
        readable=true;
        return repeated?"repeated":"loaded";
    }

    Reply history(Id id,bool allowed) const {
        if(!allowed) return {"denied"};
        const auto i=find(id);
        if(!readable || i==used) return {"unknown"};
        if(withdrawn&(1u<<i)) return {"revoked"};
        return rows[i].archive.history(true);
    }

    // Evidence is partial. Track independently known facts even when another
    // input is missing. Time from a foreign clock or session cannot advance us.
    Reply current(Id id,Tick active,const snapshot::Evidence& e) {
        const auto i=find(id);
        if(!readable || i==used) return {"unknown"};
        if(withdrawn&(1u<<i)) return {"revoked"};
        auto& s=rows[i];
        if(active!=id.session || s.clock!=e.clock || e.now<s.seen) return {"unknown"};
        s.seen=e.now;
        const auto r=s.record();
        if(e.epoch>r.epoch) s.obsolete=true;
        if(!e.mask || e.mask>31) return {"unknown"};

        // Source versions belong to the active Store. A missing computation
        // declaration must not erase a newer revision or a tighter same-version
        // deadline independently observed on an identified source.
        const bool obsolete_before=s.obsolete;
        bool missing=false,changed=false;
        for(unsigned k=0;k<5;++k) {
            const bool selected=e.mask&(1u<<k);
            if(selected!=bool(r.versions[k])) changed=true;
            if(!selected || !r.versions[k]) continue;
            if(!e.versions[k] || !e.deadlines[k]) missing=true;
            if(e.versions[k]>r.versions[k]) s.obsolete=true;
            if(e.versions[k]==r.versions[k] && e.deadlines[k])
                s.ceiling=std::min(s.ceiling,e.deadlines[k]);
        }
        if(!e.epoch || !e.api) return {"unknown"};
        for(unsigned j=i+1;j<used;++j)
            if(rows[j].key.session==active) return {"stale"};
        if(obsolete_before || e.epoch!=r.epoch || e.api!=r.contract || changed)
            return {"stale"};
        if(missing) return {"unknown"};
        auto reply=s.archive.current(e);
        if(reply.copy && e.now>=s.ceiling) return {"expired"};
        return reply;
    }
};
} // namespace rove::text_result::v1::index

// --- Single-slot compatibility ---
namespace rove::text_result::v1::snapshot {
inline int demo(int argc,char** argv) {
    const std::string_view mode(argv[1]);
    if(mode=="snapshot" && argc==2) {
        Store old(72);
        if(!old.advance(4)||!old.select(21,1)||!old.put(1,2,30)||
           !old.put(3,3,35)||!old.put(5,1,40)) return 2;
        auto r=old.compute();
        if(!r.copy || !old.advance(6) || !old.read(r.copy->id).copy) return 2;
        auto b=encode({17,6,*r.copy});
        return std::cout.write(reinterpret_cast<const char*>(b.data()),b.size()).flush()?0:2;
    }
    if(mode!="recover" || argc!=9) return 2;
    Tick a[7]{};
    for(int i=0;i<7;++i){
        std::string_view s(argv[i+2]);
        auto end=s.data()+s.size();
        auto v=std::from_chars(s.data(),end,a[i]);
        if(v.ec!=std::errc{} || v.ptr!=end) return 2;
    }
    Evidence evidence{a[0],a[1],a[2],a[3],a[4],{2,0,a[5],0,1},{50,0,a[6],0,50}};
    Store live(73);
    if(!live.put(1,1,40)||!live.select(1,1)||!live.compute().copy) return 2;
    Archive slot;
    constexpr Id origin{72,1};
    std::string_view status=slot.restore(std::cin,origin);
    if(status!="loaded") { std::cout<<"reject="<<status<<" current=unknown\n"; return 3; }
    const auto h=slot.history(true).copy;
    const auto q=slot.current(evidence);
    const auto local=live.read({73,1}).copy;
    if(!h || slot.history(false).copy || live.read(origin).copy || !local ||
       local->count!=2 || live.retained()!=1) return 4;
    std::cout<<"load="<<status<<" history="<<h->id.session<<"."<<h->id.serial
             <<" words="<<h->count<<" current="<<q.status<<" supplied="<<bool(q.copy)
             <<" live=73.1:2 archive_B="<<sizeof(Archive)<<"\n";
    return status=="loaded"?0:3;
}
}

// --- RTI1 fixtures and command stream ---
namespace rove::text_result::v1::index {
// Only synthetic data. Rebuild a preselected view using the existing Store.
// No file access, device reads, execution hooks or background tasks.
inline unsigned fixture(Tick revision,Frame& wire) {
    if(!revision || revision>4) return 0;
    wire=Frame{'R','T','I','1'};
    const auto count=static_cast<unsigned>(std::min<Tick>(revision,capacity));
    wire[4]=static_cast<unsigned char>(count);
    wire[5]=revision==4?2:0;
    detail::store(wire.data()+8,81);
    detail::store(wire.data()+16,revision);
    unsigned cursor=header;
    auto add=[&](Store& store,Tick captured) {
        const auto r=store.compute();
        if(!r.copy || !store.advance(captured) || !store.read(r.copy->id).copy ||
           cursor>maximum-4-row_size) return false;
        const auto bytes=snapshot::encode({17,captured,*r.copy});
        std::copy(bytes.begin(),bytes.end(),wire.begin()+cursor);
        cursor+=row_size;
        return true;
    };
    Store a(72);
    if(!a.advance(4)||!a.select(21,1)||!a.put(1,2,30)||!a.put(3,3,35)||
       !a.put(5,1,40)||!add(a,6)) return 0;
    if(count>=2 && (!a.advance(8)||!a.put(3,4,35)||!add(a,9))) return 0;
    if(count>=3) {
        Store b(73);
        if(!b.advance(10)||!b.select(7,2)||!b.put(1,1,24)||!b.put(2,2,40)||
           !b.put(3,1,41)||!add(b,11)) return 0;
    }
    if(cursor!=header+row_size*count) return 0;
    detail::store(wire.data()+cursor,detail::crc(wire.data(),cursor),4);
    return cursor+4;
}

inline int save_fixture(Tick revision) {
    Frame wire{};
    const auto n=fixture(revision,wire);
    if(!n) return 2;
    return std::cout.write(reinterpret_cast<const char*>(wire.data()),n).flush()?0:3;
}

inline bool parse(std::string_view s,Tick& value) {
    if(s.empty()) return false;
    auto end=s.data()+s.size();
    auto r=std::from_chars(s.data(),end,value);
    return r.ec==std::errc{} && r.ptr==end;
}
inline void print(const HistoryIndex& index,const Reply& reply) {
    std::cout<<reply.status<<' '<<index.size()<<' '<<index.generation();
    if(reply.copy) {
        const auto& r=*reply.copy;
        std::cout<<' '<<r.id.session<<' '<<r.id.serial<<' '<<r.epoch
                 <<' '<<r.produced<<' '<<r.until<<' '<<r.contract<<' '<<r.count;
        for(auto v:r.versions) std::cout<<' '<<v;
    }
    std::cout<<'\n';
}

// Local stdin only. A load line is followed by precisely N raw bytes.
// Framing errors terminate the process, semantic rejections return no payload.
inline int run(Tick minimum=1) {
    HistoryIndex index(81,minimum);
    Frame wire{};
    char line[512];
    while(std::cin.getline(line,sizeof(line))) {
        if(std::cin.eof()) return 2;
        std::string_view rest(line,static_cast<std::size_t>(std::cin.gcount()-1));
        const auto split=rest.find(' ');
        if(split==rest.npos) return 2;
        const auto op=rest.substr(0,split);
        rest.remove_prefix(split+1);
        const unsigned n=op=="load"?4:op=="history"?3:op=="current"?18:0;
        if(!n) return 2;
        Tick v[18]{};
        for(unsigned i=0;i<n;++i) {
            const auto j=rest.find(' ');
            if((j==rest.npos)!=(i+1==n) || !parse(rest.substr(0,j),v[i])) return 2;
            if(j!=rest.npos) rest.remove_prefix(j+1);
        }
        if(op=="load") {
            if(v[2]>UINT32_MAX) return 2;
            if(v[3]>maximum) {print(index,{"capacity"});return 3;}
            if(v[3] && !std::cin.read(reinterpret_cast<char*>(wire.data()),
                                     static_cast<std::streamsize>(v[3]))) {
                print(index,{"truncated"});
                return 3;
            }
            const Head head{v[0],v[1],static_cast<std::uint32_t>(v[2])};
            print(index,{index.restore(head,wire,static_cast<std::size_t>(v[3]))});
        } else if(op=="history") {
            if(v[2]>1) return 2;
            print(index,index.history({v[0],v[1]},v[2]==1));
        } else {
            snapshot::Evidence evidence{v[3],v[4],v[5],v[6],v[7],{},{}};
            std::copy_n(v+8,5,evidence.versions.begin());
            std::copy_n(v+13,5,evidence.deadlines.begin());
            print(index,index.current({v[0],v[1]},v[2],evidence));
        }
        if(!std::cout.flush()) return 3;
    }
    return std::cin.eof() && !std::cin.bad()?0:2;
}
} // namespace rove::text_result::v1::index

// --- Teaching interface. These pins were computed separately from the reader. ---
namespace rove::text_result::v1::lesson {
using index::Frame;
constexpr std::array<std::uint32_t,4> pins{4115470391u,3293595141u,3759998420u,1852515136u};

void describe(const char* view,const Reply& reply) {
    std::cout<<' '<<view<<'='<<(std::string_view(reply.status)=="history"?"available":reply.status);
    if(reply.copy) {
        const auto& r=*reply.copy;
        std::cout<<' '<<r.count<<(r.contract==1?" words":" bytes")
                 <<" (produced="<<r.produced<<", original_end="<<r.until<<')';
    }
}

// The clock, epochs, revisions and deadlines below are trusted synthetic
// exercise inputs. They are never inferred from the snapshot under review.
int review(const Frame& frame,std::size_t length,Tick min_generation,Tick generation,
           Id id,Tick now,bool show_history) {
    if(generation<1 || generation>pins.size()) return 2;
    index::HistoryIndex reader(81,min_generation);
    const index::Head head{81,generation,pins[generation-1]};
    const std::string_view load=reader.restore(head,frame,length);
    std::cout<<"view="<<generation<<" minimum="<<min_generation<<" load="<<load
             <<" id="<<id.session<<'.'<<id.serial<<" now="<<now;
    const snapshot::Evidence words{17,now,2,1,21,{2,0,generation==1?3u:4u,0,1},{30,0,35,0,40}};
    const snapshot::Evidence bytes{17,now,2,2,7,{1,2,1,0,0},{24,40,41,0,0}};
    const auto q=reader.current(id,id.session,id.session==73?bytes:words);
    describe("current",q);
    if(show_history) describe("history",reader.history(id,true));
    std::cout<<'\n';
    return load=="loaded" && std::cout.flush()?0:3;
}

int demo(bool chinese) {
    Frame three{},four{};
    if(!index::fixture(3,three) || !index::fixture(4,four)) return 4;
    std::cout<<"Rove Result History | RTI1\n"
             <<(chinese?u8"合成文本的两个版本都是五个词。只有新结果可用于当前查询。\n":
                         "Two synthetic revisions yield five words. Only the newer result qualifies.\n");
    if(review(three,three.size(),3,3,{72,1},12,true) ||
       review(three,three.size(),3,3,{72,2},12,true)) return 4;
    std::cout<<(chinese?u8"重启后，另存的第 4 代下限挡住了旧档。第 4 代中该结果已撤销。\n":
                        "On restart a separate floor of 4 blocks view 3. View 4 revokes this result.\n");
    if(review(three,three.size(),4,3,{72,2},12,true)!=3 ||
       review(four,four.size(),4,4,{72,2},12,true)) return 4;
    std::cout<<(chinese?u8"另一会话在时刻 24 到期。只可按历史读取。\n":
                        "Another session expires at tick 24. History remains available.\n");
    return review(four,four.size(),4,4,{73,1},23,false) ||
           review(four,four.size(),4,4,{73,1},24,true)?4:0;
}

int run(int argc,char** argv) {
#ifdef _WIN32
    if(_setmode(_fileno(stdin),_O_BINARY)==-1 || _setmode(_fileno(stdout),_O_BINARY)==-1) return 3;
#endif
    const std::string_view mode=argc>1?argv[1]:"";
    if(mode=="--version" && argc==2) {
        std::cout<<"Rove Result History 1.0.0-preview.1 | RTS1 RTI1 | TechABJ\n";
        return 0;
    }
    if(mode=="--help" && argc==2) {
        std::cout<<"demo [--zh]\nindex-save GENERATION > new.rti\n"
                 <<"review MINIMUM GENERATION SESSION SERIAL TICK [--history] < view.rti\n"
                 <<"index [--minimum GENERATION]\n"
                 <<"Only predeclared synthetic fixtures. Keep the minimum independently.\n";
        return 0;
    }
    if(mode=="demo" && (argc==2 || (argc==3 && std::string_view(argv[2])=="--zh")))
        return demo(argc==3);
    if(mode=="review" && (argc==7 || argc==8)) {
        if(argc==8 && std::string_view(argv[7])!="--history") return 2;
        Tick args[5]{};
        for(unsigned i=0;i<5;++i) if(!index::parse(argv[2+i],args[i])) return 2;
        if(!args[1] || args[1]>pins.size() || !args[2] || !args[3]) return 2;
        Frame frame{};
        std::cin.read(reinterpret_cast<char*>(frame.data()),frame.size());
        const auto n=static_cast<std::size_t>(std::cin.gcount());
        if(std::cin.bad() || (n==frame.size() && std::cin.peek()!=std::char_traits<char>::eof()) ||
           !std::cin.eof()) {
            std::cout<<"load=invalid-stream current=unknown\n";
            return 3;
        }
        return review(frame,n,args[0],args[1],{args[2],args[3]},args[4],argc==8);
    }
    if(mode=="index" && argc==4 && std::string_view(argv[2])=="--minimum") {
        Tick minimum=0;
        return index::parse(argv[3],minimum)?index::run(minimum):2;
    }
    if(argc==2 && std::string_view(argv[1])=="index") return index::run();
    if(argc==3 && std::string_view(argv[1])=="index-save") {
        Tick revision=0;
        return index::parse(argv[2],revision)?index::save_fixture(revision):2;
    }
    if(argc>1) return snapshot::demo(argc,argv);
    Store s(72);
    std::string op;
    unsigned a,b;
    for (;;) {
        std::cin.width(32);
        if(!(std::cin>>op)) break;
        if (!(std::cin>>a>>b)) return 2;
        Reply r{"invalid"};
        if (op=="compute") r=s.compute();
        else if (op=="read" || op=="foreign") r=s.read({op=="read"?72u:73u,a});
        else if (op=="history") r=s.history({72,a},b==1);
        else if ((op=="put" && s.put(a,b,a==2 && b==1?10:30)) ||
                 (op=="select" && s.select(a,b)) || (op=="tick" && s.advance(a))) r={"ok"};
        std::cout<<r.status<<" "<<s.retained()<<" ";
        if (r.copy) {
            auto& x=*r.copy;
            std::cout<<x.id.serial<<" "<<x.epoch<<" "<<x.contract<<" "<<x.produced<<" "<<x.until<<" "<<x.count<<" ";
            bool first=true;
            for(unsigned i=0;i<x.versions.size();++i) if(x.versions[i]){
                if(!first) std::cout<<",";
                std::cout<<i+1<<"."<<x.versions[i];
                first=false;
            }
        } else std::cout<<"-";
        std::cout<<"\n";
    }
    std::cerr<<"store_B="<<sizeof(Store)<<" record_B="<<sizeof(Record)<<"\n";
    return std::cin.eof() && std::cout.flush()?0:2;
}
} // namespace rove::text_result::v1::lesson

int main(int argc,char** argv) {
    const int status=rove::text_result::v1::lesson::run(argc,argv);
    if(status==2) std::cerr<<"Invalid input. Run --help for usage.\n";
    return status;
}
