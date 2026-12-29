// SPDX-License-Identifier: MIT
#pragma once
#include "platform.hpp"
#include <map>
#include <set>

namespace rove::setup {
constexpr std::size_t max_file=16u*1024*1024;
constexpr std::size_t max_total=64u*1024*1024;
constexpr std::size_t max_manifest=512u*1024;
constexpr std::size_t max_state=16384;
constexpr std::size_t max_versions=64;
constexpr char first[]="0.1.0-alpha.1";
constexpr char manifest_name[]="SHA256SUMS";
using Table=std::map<std::string,std::string>;

inline bool hex_digest(const std::string& s) {
    return s.size()==64 && s.find_first_not_of("0123456789abcdef")==std::string::npos;
}

inline std::vector<std::string> split(const std::string& data,char sep) {
    std::vector<std::string> parts;
    std::size_t start=0;
    for (;;) {
        const auto next=data.find(sep,start);
        parts.push_back(data.substr(start,next-start));
        if (next==std::string::npos) return parts;
        start=next+1;
    }
}

using Version=std::array<unsigned,5>;
inline Version version(const std::string& name) {
    auto number=[](const std::string& part) {
        require(!part.empty() && part.size()<=8 &&
                (part.size()==1 || part.front()!='0'),"version");
        unsigned value=0;
        for (char c:part) {
            require(c>='0' && c<='9',"version");
            value=value*10+static_cast<unsigned>(c-'0');
        }
        return value;
    };
    require(!name.empty() && name.size()<=48,"version");
    const auto pieces=split(name,'-');
    const auto core=split(pieces.front(),'.');
    require(pieces.size()<=2 && core.size()==3,"version");
    Version key{number(core[0]),number(core[1]),number(core[2]),3,0};
    if (pieces.size()==2) {
        const auto pre=split(pieces[1],'.');
        require(pre.size()==2,"version");
        if (pre[0]=="alpha") key[3]=0;
        else if (pre[0]=="beta") key[3]=1;
        else if (pre[0]=="rc") key[3]=2;
        else throw Error{"version"};
        key[4]=number(pre[1]);
    }
    return key;
}

#ifdef _WIN32
constexpr auto preview_file = "bin/rove-preview.exe";
constexpr auto notify_file = "bin/rove-notify.exe";
constexpr auto worker_file = "bin/rove-worker.exe";
constexpr auto delivery_file = "bin/rove-delivery.exe";
#else
constexpr auto preview_file = "bin/rove-preview";
constexpr auto notify_file = "bin/rove-notify";
constexpr auto worker_file = "bin/rove-worker";
constexpr auto delivery_file = "bin/rove-delivery";
#endif
inline bool program(const std::string& name) {
    return name==runtime_file || name==preview_file || name==notify_file ||
           name==manager_file || name==worker_file || name==delivery_file;
}
struct Manifest {
    Table hashes;
    std::set<std::string> dirs;
    std::string raw;
    explicit Manifest(std::string contents):raw(std::move(contents)) {
        require(!raw.empty() && raw.size()<=max_manifest && raw.back()=='\n',"manifest");
        Table spellings;
        spellings.emplace(lower(manifest_name),manifest_name);
        std::size_t start=0;
        while (start<raw.size()) {
            const auto end=raw.find('\n',start);
            require(end-start>66 && end-start<=306 && hashes.size()<2048,"manifest");
            const auto hash=raw.substr(start,64);
            const auto name=raw.substr(start+66,end-start-66);
            require(hex_digest(hash) && raw.compare(start+64,2,"  ")==0 &&
                    (hashes.empty() || hashes.rbegin()->first<name),"manifest");
            const auto names=split(name,'/');
            require(names.size()<=16,"manifest_path");
            std::string prefix;
            for (const auto& word:names) {
                require(component(word) && word.size()<=100 &&
                        word.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
                                               "0123456789._-")==std::string::npos,"manifest_path");
                prefix+=(prefix.empty() ? "" : "/")+word;
                require(word.front()!='.' || prefix==".gitattributes" || prefix==".gitignore" ||
                        prefix==".github","manifest_path");
                auto entry=spellings.emplace(lower(prefix),prefix);
                require(entry.first->second==prefix && prefix!=manifest_name &&
                        hashes.count(prefix)==0,"manifest_alias");
                if (prefix!=name) dirs.insert(prefix);
            }
            require(!dirs.count(name) && hashes.emplace(name,hash).second,"manifest_alias");
            start=end+1;
        }
        for (const char* name:{"VERSION","LICENSE","NOTICE","README.md","tools/verify.py",
                               "site/index.html",runtime_file}) {
            require(hashes.count(name)!=0,"incomplete_package");
        }
    }

    void check_layout(const std::string& release) const {
        require(version(release)>=version(first),"version");
        const bool standalone=release!=first;
        require((hashes.count(manager_file)!=0)==standalone,"package_manager");
        require((hashes.count(notify_file)!=0)==(version(release)>=version("0.1.0-alpha.5")),
                "package_notify");
        const bool clients=version(release)>=version("0.1.0-alpha.6");
        require((hashes.count(worker_file)!=0)==clients,"package_worker");
        require((hashes.count(delivery_file)!=0)==clients,"package_delivery");
#ifdef _WIN32
        require((hashes.count("RoveSetup.exe")!=0)==standalone,"package_setup");
#else
        require(!hashes.count("RoveSetup.exe"),"package_arch");
#endif
        for (const auto& [name,hash]:hashes) {
            (void)hash;
            if (name.compare(0,4,"bin/")==0)
                require(program(name),"package_arch");
        }
    }
    void inventory(const Directory& root,const std::string& prefix={}) const {
        for (const auto& part:root.entries()) {
            auto key=prefix+part;
            if (dirs.count(key)) inventory(root.child(part),key+"/");
            else require((key==manifest_name || hashes.count(key)) &&
                         root.kind(part)==Kind::file,"unlisted_file");
        }
    }
};

inline bool binary(const std::string& name) {
    return program(name) || name=="RoveSetup.exe";
}

inline void check_binary(const std::string& bytes) {
    require(bytes.size()>=64,"package_arch");
    auto p=reinterpret_cast<const unsigned char*>(bytes.data());
#ifdef _WIN32
    const auto offset=std::size_t(p[60])+(std::size_t(p[61])<<8)+
                      (std::size_t(p[62])<<16)+(std::size_t(p[63])<<24);
    require(bytes.compare(0,2,"MZ")==0 && offset<=bytes.size()-6 &&
            bytes.compare(offset,6,"PE\0\0\x64\x86",6)==0,"package_arch");
#else
    require(bytes.compare(0,6,"\x7f" "ELF\x02\x01",6)==0 && p[18]==0x3e &&
            p[19]==0,"package_arch");
#endif
}

inline Directory parent_of(Directory dir,const std::string& name,bool create=false) {
    const auto parts=split(name,'/');
    for (std::size_t i=0;i+1<parts.size();++i) dir=dir.child(parts[i],create);
    return dir;
}
inline std::string leaf(const std::string& name) {
    return name.substr(name.find_last_of('/')+1);
}

struct Image {
    std::string release;
    std::string anchor;
    Table files;
};
// Retain bytes only for the initial validated source snapshot. Nothing from a
// package is executed. The installation anchor covers the exact manifest.
inline Image inspect(const Directory& dir,const std::string& expected={},
                     const std::string& anchor={},bool retain=false) {
    require(bool(dir),"missing_package");
    Manifest manifest(dir.read(manifest_name,max_manifest));
    Image image;
    image.anchor=digest(manifest.raw);
    require(anchor.empty() || image.anchor==anchor,"manifest_changed");
    manifest.inventory(dir);
    std::size_t remaining=max_total;
    for (const auto& [name,hash]:manifest.hashes) {
        auto data=parent_of(dir,name).read(leaf(name),std::min(remaining,max_file),
                                           !retain && binary(name));
        require(!data.empty() && digest(data)==hash,"content_mismatch");
        remaining-=data.size();
        if (name=="VERSION") {
            require(data.size()<=49 && data.back()=='\n',"version");
            image.release=data.substr(0,data.size()-1);
            manifest.check_layout(image.release);
            require(expected.empty() || image.release==expected,"version_mismatch");
        }
        if (binary(name)) check_binary(data);
        if (retain) image.files.emplace(name,std::move(data));
    }
    if (retain) image.files.emplace(manifest_name,std::move(manifest.raw));
    return image;
}

struct State {
    std::string current,previous,pending;
    bool removing=false;
    Table installed; // version -> SHA-256 of SHA256SUMS, including any pending image

    std::string encode() const {
        require(installed.size()<=max_versions,"version_limit");
        std::string text=std::string("ROVE-STATE-1 ")+target+"\n"+current+"\n"+
                         previous+"\n"+pending+"\n"+(removing ? "removing\n" : "ready\n");
        for (const auto& [name,hash]:installed) text+=name+" "+hash+"\n";
        return text+digest(text)+"\n";
    }
    static State parse(const std::string& bytes) {
        const auto rows=split(bytes,'\n');
        require(rows.size()>=7 && rows.size()<=max_versions+7,"state");
        State s;
        s.current=rows[1]; s.previous=rows[2]; s.pending=rows[3];
        s.removing=rows[4]=="removing";
        for (std::size_t i=5;i+2<rows.size();++i) {
            auto row=split(rows[i],' ');
            require(row.size()==2 && version(row[0])>=version(first) &&
                    hex_digest(row[1]) && s.installed.emplace(row[0],row[1]).second,"state");
        }
        for (const auto& value:{s.current,s.previous,s.pending})
            require(value.empty() || s.installed.count(value),"state");
        require((s.current.empty() ? s.previous.empty() && s.installed.size()<=1 :
                (s.current!=s.previous && s.current!=s.pending)) &&
                (s.pending.empty() || s.pending!=s.previous) &&
                (!s.current.empty() || !s.pending.empty() || s.installed.empty()) &&
                s.encode()==bytes,"state");
        return s;
    }
};

struct Result {
    State state;
    std::size_t preserved=0;
};

class Manager {
    Result& result;
    Path location;
    Directory root,admin,versions;
    std::string initial;
    unsigned serial=0;
    bool created=false;

    static std::string marker(bool new_directory) {
        return std::string("ROVE-OWNER-1 ")+target+
               (new_directory ? "\ncreated\n" : "\nexisting\n");
    }
    std::string scratch() {
        // A crash can strand a partial write. Keep unidentified files intact.
        while (serial<100000) {
            const auto name="part-"+std::to_string(++serial);
            if (admin.kind(name)==Kind::absent) return name;
        }
        throw Error{"staging_limit"};
    }
    void persist(const State& next) {
        const auto bytes=next.encode();
        auto tmp=scratch();
        admin.create(tmp,bytes);
        if (!initial.empty())
            require(admin.read("current",max_state)==initial &&
                    !admin.has_other_streams("current"),"state_changed");
#ifdef ROVE_JOURNAL_TEST
        if (next.removing) journal_pause("before");
#endif
        admin.move(tmp,admin,"current",!initial.empty());
#ifdef ROVE_JOURNAL_TEST
        if (next.removing) journal_pause("after");
#endif
        initial=bytes;
        result.state=next;
    }
    void check(const std::string& name) const {
        require(!name.empty(),"not_installed");
        const auto names=versions.entries();
        require(std::find(names.begin(),names.end(),name)!=names.end(),"missing_version");
        inspect(versions.child(name),name,result.state.installed.at(name));
    }
    void stage(const Image& image) {
        const auto& release=image.release;
        const auto& state=result.state;
        if (state.pending.empty()) {
            require(versions.kind(release)==Kind::absent,"occupied");
            auto next=state;
            next.pending=release;
            next.installed.emplace(release,image.anchor);
            persist(next);
        }
        require(state.pending==release && state.installed.at(release)==image.anchor,
                "different_pending_package");
        // The new directory stays unpublished while staging. Files arrive via
        // exclusive same-volume publication. An identical retry fills gaps.
        const auto dest=versions.child(release,true);
        Manifest manifest(image.files.at(manifest_name));
        manifest.inventory(dest);
        auto transfer=[&](const std::string& name,const std::string& data) {
            auto parent=parent_of(dest,name,true);
            auto item=leaf(name);
            if (parent.kind(item)!=Kind::absent) {
                require(parent.read(item,max_file,binary(name))==data,"staging_conflict");
                return;
            }
            auto tmp=scratch();
            admin.create(tmp,data,binary(name));
            admin.move(tmp,parent,item);
        };
        transfer(manifest_name,manifest.raw);
        for (const auto& [name,data]:image.files)
            if (name!=manifest_name) transfer(name,data);
    }
    void apply(const Image& image,bool install) {
        const auto& state=result.state;
        require(install==state.current.empty(),install ? "already_installed" : "not_installed");
        if (!install) {
            require(version(image.release)>version(state.current),"not_newer");
            check(state.current);
        }
        if (!state.pending.empty() || !state.installed.count(image.release)) stage(image);
        require(state.installed.at(image.release)==image.anchor,"version_conflict");
        check(image.release);
        auto next=state;
        next.pending.clear();
        next.previous=state.current;
        next.current=image.release;
        persist(next);
    }

    void remove_entries(const Directory& dir,const Manifest& manifest,const std::string& prefix) {
        // Walk only paths both named in the original state-pinned
        // manifest and still spelled that way on disk. Unknown trees are opaque.
        for (const auto& part:dir.entries()) {
            const auto key=prefix+part;
            if (key==manifest_name) continue;
            const auto it=manifest.hashes.find(key);
            if (manifest.dirs.count(key) && dir.kind(part)==Kind::dir) {
                remove_entries(dir.child(part),manifest,key+"/");
                dir.remove_empty(part);
                continue;
            }
            bool same=false;
            if (it!=manifest.hashes.end() && dir.kind(part)==Kind::file) {
                try {
                    same=!dir.has_other_streams(part) && digest(dir.read(part,max_file))==it->second;
                } catch (Error) {
                    // A changed, oversized, redirected or unreadable item is retained.
                }
            }
            if (same) dir.remove_file(part);
            else ++result.preserved;
        }
    }
    void remove_image(const Directory& dir,const std::string& name,const std::string& anchor) {
        const auto names=dir.entries();
        if (std::find(names.begin(),names.end(),manifest_name)==names.end() ||
            dir.kind(manifest_name)!=Kind::file || dir.has_other_streams(manifest_name)) {
            if (!names.empty()) ++result.preserved;
            return;
        }
        std::string raw;
        try { raw=dir.read(manifest_name,max_manifest); }
        catch (Error) { ++result.preserved; return; }
        if (digest(raw)!=anchor) { ++result.preserved; return; }
        Manifest manifest(std::move(raw));
        manifest.check_layout(name);
        remove_entries(dir,manifest,"");
        require(dir.read(manifest_name,max_manifest)==manifest.raw,"manifest_changed");
        dir.remove_file(manifest_name);
    }
    void remove_program() {
        if (!result.state.removing) {
            auto next=result.state;
            next.removing=true;
            persist(next);
        }
        if (versions) {
            for (const auto& name:versions.entries()) {
                auto match=result.state.installed.find(name);
                if (match==result.state.installed.end() || versions.kind(name)!=Kind::dir) {
                    ++result.preserved;
                    continue;
                }
                remove_image(versions.child(name),name,match->second);
                versions.remove_empty(name);
            }
            versions=Directory{};
            root.remove_empty("versions");
        }
        require(admin.read("current",max_state)==initial && !admin.has_other_streams("current"),
                "state_changed");
        admin.remove_file("current");
        result.state=State{};
    }
    void finish_uninstall() {
        require(admin.read("owner",128)==marker(created) && !admin.has_other_streams("owner"),
                "invalid_owner");
        admin.remove_file("owner");
        admin=Directory{};
        if (!root.remove_empty(".rove")) ++result.preserved;
        if (created && root.entries().empty()) {
            root=Directory{};
            Directory::walk(location.parent_path()).remove_empty(location.filename());
        }
    }
public:
    explicit Manager(Result& out):result(out) {}
    void run(const std::string& action,const Path& destination,const Path& source) {
        location=local_path(destination);
        const bool install=action=="install";
        const bool update=action=="update";
        const bool status=action=="status";
        const bool uninstall=action=="uninstall";
        Image image;
        Path from;
        if (install || update) {
            from=local_path(source);
            require(!overlaps(from,location),"overlap");
            if (install) image=inspect(Directory::walk(from),{},{},true);
        }
        root=Directory::walk(location,install,&created);
        if (!root) {
            if (status) return;
            throw Error{"not_installed"};
        }
        const bool fresh=root.kind(".rove")==Kind::absent;
        for (const auto& item:root.entries()) {
            if (lower(item)==".rove" || lower(item)=="versions")
                require(lower(item)==item,"reserved_alias");
        }
        if (fresh) {
            if (status) return;
            require(install,"not_installed");
            require(root.entries().empty(),"foreign_root");
        }
        admin=root.child(".rove",fresh,fresh);
        for (const auto& item:admin.entries()) {
            if (lower(item)=="owner" || lower(item)=="current")
                require(lower(item)==item,"reserved_alias");
        }
        if (status && admin.kind("owner")==Kind::absent && admin.kind("current")==Kind::absent)
            return;
        {
            // A non-blocking OS lock dies with the process. It is independent
            // of the current pointer, which is atomically replaced on commit.
            auto lock=admin.open("owner",fresh ? Access::new_lock : Access::lock);
            if (fresh) {
                lock.write(marker(created));
                admin.sync();
            } else {
                const auto owner=lock.read(128);
                created=(owner==marker(true));
                require(owner==marker(created),"invalid_owner");
            }
            // An existing owner never proves that a missing journal is empty.
            // Even a first-install crash must not authorize a second writer.
            if (!fresh) {
                require(admin.kind("current")!=Kind::absent,"journal_missing");
                initial=admin.read("current",max_state);
                result.state=State::parse(initial);
            }
            const auto& state=result.state;
            if (status) return;
            require(!state.removing || uninstall,"removal_in_progress");
            if (root.kind("versions")!=Kind::absent)
                versions=root.child("versions");
            else if (install && state.current.empty())
                versions=root.child("versions",true,true);
            else require(uninstall,"missing_versions");

            if (update) image=inspect(Directory::walk(from),{},{},true);
            if (install || update) apply(image,install);
            else if (action=="verify") check(state.current);
            else if (action=="rollback") {
                require(state.pending.empty(),"update_in_progress");
                require(!state.previous.empty(),"no_previous");
                check(state.previous);
                auto next=state;
                std::swap(next.current,next.previous);
                persist(next);
            } else if (uninstall) {
#ifdef _WIN32
                std::wstring self(32768,L'\0');
                auto n=GetModuleFileNameW(nullptr,self.data(),static_cast<DWORD>(self.size()));
                require(n>0 && n<self.size(),"manager_location");
                self.resize(n);
                if (self.compare(0,4,L"\\\\?\\")==0) self.erase(0,4);
                require(!overlaps(local_path(Path(self)),location/"versions"),"manager_in_use");
#endif
                remove_program();
            }
            else throw Error{"usage"};
        }
        if (uninstall) finish_uninstall();
    }
};
} // namespace rove::setup
