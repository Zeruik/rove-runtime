// SPDX-License-Identifier: MIT
#pragma once
// Native operations on checked local directories. No process launch or shell.
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <bcrypt.h>
#else
#include <dirent.h>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>
#endif
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdint>
#include <filesystem>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#ifndef _WIN32
// OpenSSL 3's published one-shot SHA256 ABI. Link against libcrypto.so.3.
extern "C" unsigned char* SHA256(const unsigned char*, std::size_t, unsigned char*);
#endif

namespace rove::setup {
namespace fs = std::filesystem;
using Path = fs::path;
struct Error { const char* code; };
inline void require(bool ok, const char* code) { if (!ok) throw Error{code}; }

#ifdef _WIN32
constexpr auto target = "windows-x86_64";
constexpr auto runtime_file = "bin/rove-runtime.exe";
constexpr auto manager_file = "bin/rove-manage.exe";
using Handle = HANDLE;
inline Handle bad() { return INVALID_HANDLE_VALUE; }
inline void release(Handle h) { CloseHandle(h); }
#else
constexpr auto target = "linux-x86_64";
constexpr auto runtime_file = "bin/rove-runtime";
constexpr auto manager_file = "bin/rove-manage";
using Handle = int;
inline Handle bad() { return -1; }
inline void release(Handle h) { ::close(h); }
#endif

inline std::string digest(const std::string& bytes) {
    std::array<unsigned char,32> sum{};
#ifdef _WIN32
    struct Hasher {
        BCRYPT_ALG_HANDLE alg{};
        BCRYPT_HASH_HANDLE hash{};
        ~Hasher() {
            if (hash) BCryptDestroyHash(hash);
            if (alg) BCryptCloseAlgorithmProvider(alg,0);
        }
    } h;
    require(bytes.size() <= 0xffffffffULL &&
            BCryptOpenAlgorithmProvider(&h.alg,BCRYPT_SHA256_ALGORITHM,nullptr,0) >= 0 &&
            BCryptCreateHash(h.alg,&h.hash,nullptr,0,nullptr,0,0) >= 0 &&
            BCryptHashData(h.hash,reinterpret_cast<PUCHAR>(const_cast<char*>(bytes.data())),
                           static_cast<ULONG>(bytes.size()),0) >= 0 &&
            BCryptFinishHash(h.hash,sum.data(),static_cast<ULONG>(sum.size()),0) >= 0,"sha256");
#else
    require(SHA256(reinterpret_cast<const unsigned char*>(bytes.data()),bytes.size(),sum.data())
            ==sum.data(),"sha256");
#endif
    constexpr char alphabet[] = "0123456789abcdef";
    std::string result;
    result.reserve(64);
    for (auto b:sum) {
        result.push_back(alphabet[b >> 4]);
        result.push_back(alphabet[b & 15]);
    }
    return result;
}

inline std::string lower(std::string s) {
    for (char& c:s) if (c >= 'A' && c <= 'Z') c = static_cast<char>(c-'A'+'a');
    return s;
}
inline bool component(const std::string& name) {
    if (name.empty() || name.back()=='.' || name.back()==' ' ||
        name.find_first_of("/\\:*?\"<>|") != std::string::npos) return false;
    for (unsigned char c:name) if (c<32 || c==127) return false;
    auto base=lower(name.substr(0,name.find('.')));
    while (!base.empty() && base.back()==' ') base.pop_back();
    if (base=="con" || base=="prn" || base=="aux" || base=="nul" ||
        base=="clock$" || base=="conin$" || base=="conout$") return false;
    if (base.compare(0,3,"com")==0 || base.compare(0,3,"lpt")==0) {
        auto n=base.substr(3);
        if ((n.size()==1 && n.front()>='0' && n.front()<='9') ||
            n=="\xc2\xb9" || n=="\xc2\xb2" || n=="\xc2\xb3") return false;
    }
    return true;
}

// Validate lexical components before looking up the path, including on Windows
// where a colon, a device name or a UNC prefix has special meaning.
inline Path local_path(const Path& input) {
    require(!input.empty(),"path_required");
    auto s=input.u8string();
    std::replace(s.begin(),s.end(),'\\','/');
    require(s.compare(0,2,"//")!=0,"local_path");
#ifdef _WIN32
    require(input.is_absolute() || (!input.has_root_name() && !input.has_root_directory()),
            "local_path");
#endif
    for (const auto& v:input.relative_path())
        require(v.empty() || v=="." || component(v.u8string()),"unsafe_path");
    auto p=fs::absolute(input).lexically_normal();
    if (p.filename().empty() && p!=p.root_path()) p=p.parent_path();
    require(p.is_absolute() && p!=p.root_path(),"unsafe_path");
#ifdef _WIN32
    const auto drive=p.root_name().native();
    require(drive.size()==2 && drive[1]==L':',"local_path");
    const auto type=GetDriveTypeW(p.root_path().c_str());
    require(type==DRIVE_FIXED || type==DRIVE_REMOVABLE || type==DRIVE_RAMDISK,"local_path");
#endif
    for (const auto& v:p.relative_path()) require(component(v.u8string()),"unsafe_path");
    return p;
}
inline bool overlaps(const Path& a,const Path& b) {
    auto i=a.begin(),j=b.begin();
    for (;i!=a.end() && j!=b.end();++i,++j) {
#ifdef _WIN32
        if (CompareStringOrdinal(i->c_str(),-1,j->c_str(),-1,TRUE)!=CSTR_EQUAL) return false;
#else
        if (lower(i->u8string())!=lower(j->u8string())) return false;
#endif
    }
    return true;
}

struct Resource {
    Handle h;
    explicit Resource(Handle value):h(value) {}
    Resource(const Resource&)=delete;
    Resource& operator=(const Resource&)=delete;
    Resource(Resource&& other) noexcept :h(std::exchange(other.h,bad())) {}
    ~Resource() { if (h!=bad()) release(h); }
};

enum class Kind { absent, file, dir, unsafe };
enum class Access { read, create, new_lock, lock };
struct File {
    Resource fd;
    explicit File(Handle value):fd(value) {}
    std::string read(std::size_t maximum) const {
#ifdef _WIN32
        LARGE_INTEGER size{};
        require(GetFileSizeEx(fd.h,&size)!=0,"read");
        const auto n=size.QuadPart;
#else
        struct stat info{};
        require(::fstat(fd.h,&info)==0,"read");
        const auto n=info.st_size;
#endif
        require(n>=0 && static_cast<std::uint64_t>(n)<=maximum,"size_limit");
        std::string data(static_cast<std::size_t>(n)+1,'\0');
        std::size_t pos=0;
        while (pos<data.size()) {
#ifdef _WIN32
            DWORD count{};
            require(ReadFile(fd.h,data.data()+pos,static_cast<DWORD>(data.size()-pos),
                             &count,nullptr)!=0,"read");
#else
            const auto count=::read(fd.h,data.data()+pos,data.size()-pos);
            if (count<0 && errno==EINTR) continue;
            if (count<0 && errno==ENODATA) throw Error{"storage_no_data"};
            require(count>=0,"read");
#endif
            if (!count) break;
            pos+=static_cast<std::size_t>(count);
        }
        require(pos==data.size()-1,"changed");
        data.resize(pos);
        return data;
    }
    void write(const std::string& data) const {
        std::size_t pos=0;
        while (pos<data.size()) {
#ifdef _WIN32
            DWORD count{};
            require(WriteFile(fd.h,data.data()+pos,static_cast<DWORD>(data.size()-pos),
                              &count,nullptr)!=0 && count!=0,"write");
#else
            const auto count=::write(fd.h,data.data()+pos,data.size()-pos);
            if (count<0 && errno==EINTR) continue;
            require(count>0,"write");
#endif
            pos+=static_cast<std::size_t>(count);
        }
#ifdef _WIN32
        require(FlushFileBuffers(fd.h)!=0,"flush");
#else
        require(::fsync(fd.h)==0,"flush");
#endif
    }
};

class Directory {
    // Linux resolves every leaf against an already-open directory descriptor.
    // Windows keeps non-delete-sharing handles to the checked ancestor chain.
    struct Node {
        Resource fd;
        std::shared_ptr<Node> parent;
        Node(Resource&& f,std::shared_ptr<Node> prev):fd(std::move(f)),parent(std::move(prev)) {}
    };
    std::shared_ptr<Node> node;
    Path path;
    Handle handle() const { return node->fd.h; }
    Directory(Path name, std::shared_ptr<Node> parent, Resource&& fd)
        :node(std::make_shared<Node>(std::move(fd),std::move(parent))),path(std::move(name)) {}
#ifdef _WIN32
    static Resource open_dir(const Path& p) {
        Resource f(CreateFileW(p.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE,
                               nullptr,OPEN_EXISTING,FILE_FLAG_BACKUP_SEMANTICS|
                               FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
        BY_HANDLE_FILE_INFORMATION info{};
        require(f.h!=bad() && GetFileInformationByHandle(f.h,&info) &&
                (info.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)!=0 &&
                !(info.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT),"unsafe_directory");
        return f;
    }
#endif
public:
    Directory()=default;
    explicit operator bool() const { return bool(node); }
    static Directory volume(const Path& selected) {
        auto p=selected.root_path();
#ifdef _WIN32
        p=Path(std::wstring(L"\\\\?\\")+p.native());
        return Directory(p,nullptr,open_dir(p));
#else
        Resource f(::open(p.c_str(),O_CLOEXEC|O_DIRECTORY|O_NOFOLLOW|O_RDONLY));
        require(f.h!=bad(),"directory");
        return Directory(p,nullptr,std::move(f));
#endif
    }
    void sync() const {
#ifndef _WIN32
        require(::fsync(handle())==0,"flush_directory");
#endif
    }
    Kind kind(const Path& name) const {
        require(component(name.u8string()),"unsafe_path");
#ifdef _WIN32
        const auto p=path/name;
        const DWORD attr=GetFileAttributesW(p.c_str());
        if (attr==INVALID_FILE_ATTRIBUTES) {
            const DWORD err=GetLastError();
            require(err==ERROR_FILE_NOT_FOUND || err==ERROR_PATH_NOT_FOUND,"unreadable");
            return Kind::absent;
        }
        if (attr&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DEVICE)) return Kind::unsafe;
        // Reject alternate 8.3 names that could refer to another user's entry.
        if (name.native().find(L'~')!=std::wstring::npos) {
            WIN32_FIND_DATAW entry{};
            auto finder=FindFirstFileW(p.c_str(),&entry);
            require(finder!=INVALID_HANDLE_VALUE,"unreadable");
            FindClose(finder);
            if (CompareStringOrdinal(entry.cFileName,-1,name.c_str(),-1,TRUE)!=CSTR_EQUAL)
                return Kind::unsafe;
        }
        return attr&FILE_ATTRIBUTE_DIRECTORY ? Kind::dir : Kind::file;
#else
        struct stat info{};
        if (::fstatat(handle(),name.c_str(),&info,AT_SYMLINK_NOFOLLOW)<0) {
            if (errno==ENODATA) throw Error{"storage_no_data"};
            require(errno==ENOENT,"unreadable");
            return Kind::absent;
        }
        if (S_ISDIR(info.st_mode)) return Kind::dir;
        if (S_ISREG(info.st_mode) && info.st_nlink==1) return Kind::file;
        return Kind::unsafe;
#endif
    }
    Directory child(const Path& name,bool create=false,bool exclusive=false) const {
        auto k=kind(name);
        if (exclusive) require(k==Kind::absent,"occupied");
        const auto p=path/name;
        if (create && k==Kind::absent) {
#ifdef _WIN32
            require(CreateDirectoryW(p.c_str(),nullptr)!=0,"create_directory");
#else
            require(::mkdirat(handle(),name.c_str(),0700)==0,"create_directory");
#endif
            sync();
        } else require(k==Kind::dir,"unsafe_directory");
#ifdef _WIN32
        return Directory(p,node,open_dir(p));
#else
        Resource f(::openat(handle(),name.c_str(),O_CLOEXEC|O_DIRECTORY|O_NOFOLLOW|O_RDONLY));
        require(f.h!=bad(),"unsafe_directory");
        return Directory(p,node,std::move(f));
#endif
    }
    static Directory walk(const Path& selected,bool create=false,bool* created=nullptr) {
        auto d=volume(selected);
        for (const auto& part:selected.relative_path()) {
            const bool missing=d.kind(part)==Kind::absent;
            if (missing && !create) return {};
            if (created) *created=missing;
            d=d.child(part,create,missing);
        }
        return d;
    }
    std::vector<std::string> entries(std::size_t limit=4096) const {
        std::vector<std::string> result;
        auto add=[&](std::string name) {
            if (name=="." || name=="..") return;
            require(result.size()<limit,"entry_limit");
            result.emplace_back(std::move(name));
        };
#ifdef _WIN32
        WIN32_FIND_DATAW item{};
        struct Search { HANDLE h; ~Search(){ if (h!=bad()) FindClose(h); } };
        Search search{FindFirstFileW((path/L"*").c_str(),&item)};
        if (search.h==bad()) {
            require(GetLastError()==ERROR_FILE_NOT_FOUND,"list");
            return result;
        }
        do { add(Path(item.cFileName).u8string()); } while (FindNextFileW(search.h,&item));
        require(GetLastError()==ERROR_NO_MORE_FILES,"list");
#else
        Resource fd(::openat(handle(),".",O_CLOEXEC|O_DIRECTORY|O_NOFOLLOW|O_RDONLY));
        require(fd.h!=bad(),"list");
        struct Stream { DIR* p; ~Stream(){ if (p) ::closedir(p); } };
        Stream stream{::fdopendir(fd.h)};
        require(stream.p!=nullptr,"list");
        fd.h=bad();
        for (;;) {
            errno=0;
            const auto* item=::readdir(stream.p);
            if (!item) {
                require(errno==0,"list");
                break;
            }
            add(item->d_name);
        }
#endif
        return result;
    }
    File open(const Path& name,Access access=Access::read,bool executable=false) const {
        const bool writing=access==Access::create || access==Access::new_lock;
        const bool locking=access==Access::new_lock || access==Access::lock;
        const auto message=locking ? "busy_or_invalid_owner" : "unsafe_file";
        require(kind(name)==(writing ? Kind::absent : Kind::file),message);
#ifdef _WIN32
        (void)executable;
        File f(CreateFileW((path/name).c_str(),GENERIC_READ|((writing||locking)?GENERIC_WRITE:0),
                           FILE_SHARE_READ,nullptr,writing ? CREATE_NEW : OPEN_EXISTING,
                           FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
        BY_HANDLE_FILE_INFORMATION info{};
        require(f.fd.h!=bad() && GetFileType(f.fd.h)==FILE_TYPE_DISK &&
                GetFileInformationByHandle(f.fd.h,&info) && info.nNumberOfLinks==1 &&
                !(info.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY)),message);
#else
        const int flags=(writing||locking ? O_RDWR : O_RDONLY) | O_CLOEXEC | O_NOFOLLOW |
            O_NONBLOCK | (writing ? O_CREAT|O_EXCL : 0);
        File f(::openat(handle(),name.c_str(),flags,executable ? 0700 : 0600));
        struct stat info{};
        require(f.fd.h!=bad() && ::fstat(f.fd.h,&info)==0 && S_ISREG(info.st_mode) &&
                info.st_nlink==1,message);
        if (locking) require(::flock(f.fd.h,LOCK_EX|LOCK_NB)==0,message);
        if (executable) require((info.st_mode&S_IXUSR)!=0,"not_executable");
#endif
        return f;
    }
    std::string read(const Path& name,std::size_t maximum,bool executable=false) const {
        return open(name,Access::read,executable).read(maximum);
    }
    void create(const Path& name,const std::string& data,bool executable=false) const {
        open(name,Access::create,executable).write(data);
        sync();
    }
    void move(const Path& from,const Directory& to,const Path& dest,bool replace=false) const {
        const auto kindFrom=kind(from);
        require(kindFrom==Kind::file || (!replace && kindFrom==Kind::dir),"unsafe_source");
        require(to.kind(dest)==(replace ? Kind::file : Kind::absent),"occupied");
#ifdef _WIN32
        const auto flags=MOVEFILE_WRITE_THROUGH | (replace ? MOVEFILE_REPLACE_EXISTING : 0);
        require(MoveFileExW((path/from).c_str(),(to.path/dest).c_str(),flags)!=0,"publish");
#else
        if (replace) {
            require(::renameat(handle(),from.c_str(),to.handle(),dest.c_str())==0,"publish");
        } else {
            // DrvFS may reject RENAME_NOREPLACE. In that case publish the
            // same-volume regular file via an exclusive hard link. Refuse
            // unsupported filesystems rather than overwrite an unknown target.
            if (::syscall(SYS_renameat2,handle(),from.c_str(),to.handle(),dest.c_str(),1)!=0) {
                require((errno==EINVAL || errno==ENOSYS || errno==EOPNOTSUPP) &&
                        kindFrom==Kind::file && ::linkat(handle(),from.c_str(),to.handle(),
                                                       dest.c_str(),0)==0,"publish_no_replace");
                require(::unlinkat(handle(),from.c_str(),0)==0,"unlink_scratch");
            }
        }
#endif
        to.sync();
        sync();
    }
    bool has_other_streams(const Path& name) const {
#ifdef _WIN32
        WIN32_FIND_STREAM_DATA entry{};
        const auto finder=FindFirstStreamW((path/name).c_str(),FindStreamInfoStandard,&entry,0);
        if (finder==INVALID_HANDLE_VALUE) {
            const auto e=GetLastError();
            return e!=ERROR_INVALID_PARAMETER && e!=ERROR_HANDLE_EOF;
        }
        bool extra=false;
        do { if (std::wstring(entry.cStreamName)!=L"::$DATA") extra=true; }
        while (FindNextStreamW(finder,&entry));
        const auto err=GetLastError();
        FindClose(finder);
        return extra || err!=ERROR_HANDLE_EOF;
#else
        (void)name;
        return false;
#endif
    }
    void remove_file(const Path& name) const {
        require(kind(name)==Kind::file,"unsafe_file");
#ifdef _WIN32
        require(DeleteFileW((path/name).c_str())!=0,"remove_file");
#else
        require(::unlinkat(handle(),name.c_str(),0)==0,"remove_file");
#endif
        sync();
    }
    // Directory removal never recurses. The OS checks for retained files.
    bool remove_empty(const Path& name) const {
        require(kind(name)==Kind::dir,"unsafe_directory");
#ifdef _WIN32
        if (!RemoveDirectoryW((path/name).c_str())) {
            if (GetLastError()==ERROR_DIR_NOT_EMPTY) return false;
            throw Error{"remove_directory"};
        }
#else
        if (::unlinkat(handle(),name.c_str(),AT_REMOVEDIR)!=0) {
            if (errno==ENOTEMPTY || errno==EEXIST) return false;
            throw Error{"remove_directory"};
        }
#endif
        sync();
        return true;
    }
};
} // namespace rove::setup
