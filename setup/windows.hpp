// SPDX-License-Identifier: MIT
#pragma once
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include <windows.h>
#include <bcrypt.h>
#include <commctrl.h>
#include <shlobj.h>
#include <shobjidl.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include "../src/paths.hpp"

namespace setup {
namespace fs = std::filesystem;
using Str = std::wstring;
using Path = fs::path;
using Bytes = std::vector<unsigned char>;
inline constexpr wchar_t version[] = L"0.1.0-alpha.5";
inline constexpr wchar_t contact[] = L"TechABJ <zeruik@qq.com>";
enum class Action { install, update, rollback, verify, uninstall, remove_links, status };
enum class Place : unsigned { desktop, programs, startup };
constexpr std::array<const wchar_t*,3> names{L"desktop",L"programs",L"startup"};
struct Context { Path package, sandbox; };
struct Report {
    bool ok = false;
    Str current, previous, error, pending;
    bool removing = false;
    unsigned preserved = 0, changed = 0, warnings = 0;
};

inline void require(bool condition, const char* reason) {
    if (!condition) throw std::runtime_error(reason);
}
struct Handle {
    HANDLE h = nullptr;
    Handle() = default;
    explicit Handle(HANDLE value) : h(value) {}
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    explicit operator bool() const { return h && h != INVALID_HANDLE_VALUE; }
    void close() { if (*this) CloseHandle(h); h = nullptr; }
    ~Handle() { close(); }
};
template<class T> struct Com {
    T* p = nullptr;
    Com() = default;
    Com(const Com&) = delete;
    Com& operator=(const Com&) = delete;
    ~Com() { if (p) p->Release(); }
};
struct Apartment {
    const HRESULT result = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
    ~Apartment() { if (SUCCEEDED(result)) CoUninitialize(); }
};
inline Path known(REFKNOWNFOLDERID id) {
    PWSTR raw = nullptr;
    const auto hr = SHGetKnownFolderPath(id, KF_FLAG_DONT_VERIFY, nullptr, &raw);
    std::unique_ptr<wchar_t, decltype(&CoTaskMemFree)> release(raw,CoTaskMemFree);
    require(SUCCEEDED(hr) && raw, "known_folder");
    return Path(raw);
}
inline bool local(const Path& path) {
    const auto& s = path.native();
    if (s.size() < 4 || s.size() > 240 || s[1] != L':' || s[2] != L'\\' ||
        s.find_first_of(L"\"*?<>|") != Str::npos ||
        !rove::platform::windows_file_name(path.u8string())) return false;
    for (const auto& part : path.relative_path()) {
        const auto& name = part.native();
        if (name.empty() || name.back() == L'.' || name.back() == L' ' ||
            std::any_of(name.begin(), name.end(), [](wchar_t c) { return c < 32; })) return false;
    }
    const auto drive = GetDriveTypeW(path.root_path().c_str());
    if (drive != DRIVE_FIXED && drive != DRIVE_REMOVABLE && drive != DRIVE_RAMDISK) return false;
    Path prefix = path.root_path();
    for (const auto& segment : path.relative_path()) {
        prefix /= segment;
        const DWORD attr = GetFileAttributesW(prefix.c_str());
        if (attr == INVALID_FILE_ATTRIBUTES) {
            const DWORD error = GetLastError();
            return error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND;
        }
        if (attr & FILE_ATTRIBUTE_REPARSE_POINT) return false;
    }
    return true;
}
inline Path destination(const Context& ctx, Str text) {
    std::replace(text.begin(),text.end(),L'/',L'\\');
    while (text.size()>3 && text.back()==L'\\') text.pop_back();
    Path root(text);
#ifdef ROVE_SETUP_TEST
    require(root.parent_path() == ctx.sandbox, "sandbox_destination");
#else
    (void)ctx;
#endif
    require(local(root), "local_destination");
    return root;
}
inline Context context() {
    std::array<wchar_t,32768> buf{};
    const auto n = GetModuleFileNameW(nullptr,buf.data(),static_cast<DWORD>(buf.size()));
    require(n && n < buf.size(), "package_path");
    Context ctx{Path(Str(buf.data(),n)).parent_path(),{}};
    require(local(ctx.package), "package_path");
#ifdef ROVE_SETUP_TEST
    ctx.sandbox = ctx.package.parent_path();
    require(ctx.sandbox.filename().wstring().rfind(L"windows-setup-",0) == 0 &&
            ctx.sandbox.parent_path().filename() == L"build", "sandbox_required");
#endif
    return ctx;
}
inline Path default_root(const Context& ctx) {
#ifdef ROVE_SETUP_TEST
    return ctx.sandbox / L"Rove 安装 test";
#else
    (void)ctx;
    return known(FOLDERID_LocalAppData) / L"Programs" / L"Rove Runtime";
#endif
}
inline Path shell_location(const Context& ctx, unsigned place) {
#ifdef ROVE_SETUP_TEST
    return ctx.sandbox / L"shell" / names.at(place);
#else
    (void)ctx;
    return known(place==0 ? FOLDERID_Desktop : place==1 ? FOLDERID_Programs : FOLDERID_Startup);
#endif
}

// Windows CRT quoting. In a quoted argument a run of trailing backslashes must
// be doubled. Escaped quotes follow the same 2n+1 rule.
inline Str quote(const Str& word) {
    Str out = L"\"";
    std::size_t slash = 0;
    for (const wchar_t ch : word) {
        if (ch == L'\\') { ++slash; continue; }
        if (ch == L'"') out.append(2*slash+1,L'\\');
        else out.append(slash,L'\\');
        slash = 0;
        out += ch;
    }
    out.append(2*slash,L'\\');
    return out + L"\"";
}

// Narrow, bounded parser for the local manager's flat ASCII response. Neither
// paths nor free-form subprocess diagnostics are displayed or used as commands.
class Reply {
    const std::string& text;
    std::size_t pos = 0;
    void ws() { while (pos < text.size() && std::strchr(" \t\r\n",text[pos])) ++pos; }
    bool accept(char c) {
        ws();
        if (pos >= text.size() || text[pos] != c) return false;
        ++pos;
        return true;
    }
    Str token() {
        require(accept('"'),"manager_reply");
        Str s;
        while (pos < text.size() && text[pos] != '"') {
            const char c = text[pos++];
            require(s.size() < 100 && ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                    (c >= '0' && c <= '9') || c=='-' || c=='_' || c=='.' || c=='+'),"manager_reply");
            s += static_cast<wchar_t>(c);
        }
        require(accept('"'),"manager_reply");
        return s;
    }
    Str release() {
        auto s = token();
        require(s.empty() || (s.size() <= 64 && s.front() >= L'0' && s.front() <= L'9' &&
                s.back() != L'.' && s.find(L"..") == Str::npos), "manager_version");
        return s;
    }
public:
    explicit Reply(const std::string& json) : text(json) {}
    Report parse(DWORD exit_code) {
        Report r;
        unsigned seen=0;
        require(text.size() <= 2048 && text.find('\0')==std::string::npos && accept('{'),"manager_reply");
        do {
            const auto key = token();
            require(accept(':'),"manager_reply");
            ws();
            unsigned bit=0;
            if (key==L"ok" || key==L"removing") {
                bit=key==L"ok" ? 1u : 32u;
                if (text.compare(pos,4,"true")==0) {
                    (bit==1 ? r.ok : r.removing)=true;
                    pos+=4;
                }
                else { require(text.compare(pos,5,"false")==0,"manager_reply"); pos+=5; }
            } else if (key==L"current") { bit=2; r.current=release(); }
            else if (key==L"previous") { bit=4; r.previous=release(); }
            else if (key==L"error") { bit=8; r.error=token(); }
            else if (key==L"pending") { bit=64; r.pending=release(); }
            else if (key==L"contact") {
                bit=128;
                static constexpr char identity[]="\"TechABJ <zeruik@qq.com>\"";
                require(text.compare(pos,sizeof(identity)-1,identity)==0,"manager_contact");
                pos+=sizeof(identity)-1;
            }
            else if (key==L"preserved") {
                bit=16;
                const auto start=pos;
                while (pos<text.size() && text[pos]>='0' && text[pos]<='9') {
                    require(pos-start<9,"manager_reply");
                    r.preserved = r.preserved*10 + static_cast<unsigned>(text[pos++]-'0');
                }
                require(pos>start,"manager_reply");
            } else throw std::runtime_error("manager_reply");
            require((seen & bit)==0,"manager_reply");
            seen |= bit;
        } while (accept(','));
        require(accept('}'),"manager_reply");
        ws();
        require(pos==text.size() && (seen & 15)==15 && (exit_code==0)==r.ok &&
                r.error.empty()==r.ok, "manager_reply");
        return r;
    }
};

struct Attributes {
    std::vector<unsigned char> storage;
    LPPROC_THREAD_ATTRIBUTE_LIST list = nullptr;
    Attributes() {
        SIZE_T n=0;
        InitializeProcThreadAttributeList(nullptr,1,0,&n);
        require(n>0,"process_handles");
        storage.resize(n);
        auto* p=reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(storage.data());
        require(InitializeProcThreadAttributeList(p,1,0,&n)!=FALSE,"process_handles");
        list=p;
    }
    ~Attributes() { if (list) DeleteProcThreadAttributeList(list); }
};

inline Report manager(const Context& ctx, Action action, const Path& root) {
    const Path exe = ctx.package / L"bin" / L"rove-manage.exe";
    require(local(exe) && fs::is_regular_file(exe), "manager_missing");
    const wchar_t* verbs[] = {L"install",L"update",L"rollback",L"verify",L"uninstall",L"status",L"status"};
    Str args=quote(exe.native()) + L" " + verbs[static_cast<unsigned>(action)];
    if (action==Action::install || action==Action::update)
        args += L" --source " + quote(ctx.package.native());
    args += L" --root " + quote(root.native());

    SECURITY_ATTRIBUTES security{sizeof(SECURITY_ATTRIBUTES),nullptr,TRUE};
    Handle read,write;
    require(CreatePipe(&read.h,&write.h,&security,4096)!=FALSE &&
            SetHandleInformation(read.h,HANDLE_FLAG_INHERIT,0)!=FALSE,"manager_pipe");
    Handle null_file(CreateFileW(L"NUL",GENERIC_READ|GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE,
                                  &security,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr));
    require(static_cast<bool>(null_file),"manager_pipe");
    HANDLE allowed[]={write.h,null_file.h};
    Attributes attrs;
    require(UpdateProcThreadAttribute(attrs.list,0,PROC_THREAD_ATTRIBUTE_HANDLE_LIST,allowed,
                                      sizeof(allowed),nullptr,nullptr)!=FALSE,"process_handles");
    STARTUPINFOEXW si{};
    si.StartupInfo.cb=sizeof(si);
    si.StartupInfo.dwFlags=STARTF_USESTDHANDLES;
    si.StartupInfo.hStdInput=null_file.h;
    si.StartupInfo.hStdOutput=write.h;
    si.StartupInfo.hStdError=null_file.h;
    si.lpAttributeList=attrs.list;
    PROCESS_INFORMATION pi{};
    require(CreateProcessW(exe.c_str(),args.data(),nullptr,nullptr,TRUE,
              CREATE_NO_WINDOW|EXTENDED_STARTUPINFO_PRESENT,nullptr,ctx.package.c_str(),
              &si.StartupInfo,&pi)!=FALSE,"manager_launch");
    Handle process(pi.hProcess),thread(pi.hThread);
    write.close();
    std::string response;
    std::array<char,1024> buf{};
    DWORD n=0;
    while (ReadFile(read.h,buf.data(),static_cast<DWORD>(buf.size()),&n,nullptr) && n) {
        if (response.size()<=2048) response.append(buf.data(),n);
    }
    DWORD exit_code=1;
    require(WaitForSingleObject(process.h,INFINITE)==WAIT_OBJECT_0 &&
            GetExitCodeProcess(process.h,&exit_code)!=FALSE, "manager_wait");
    return Reply(response).parse(exit_code);
}

// IShellLink writes into a memory stream. No shell verb, URL handler,
// machine-wide registration or arbitrary executable is launched.
inline Bytes shortcut_bytes(const Path& site, const Path& icon) {
    require(local(site) && local(icon) && fs::is_regular_file(site) && fs::is_regular_file(icon),
            "viewer_missing");
    Com<IShellLinkW> link;
    require(SUCCEEDED(CoCreateInstance(CLSID_ShellLink,nullptr,CLSCTX_INPROC_SERVER,
                                      IID_IShellLinkW,reinterpret_cast<void**>(&link.p))),"shortcut");
    require(SUCCEEDED(link.p->SetPath(site.c_str())) &&
            SUCCEEDED(link.p->SetWorkingDirectory(site.parent_path().c_str())) &&
            SUCCEEDED(link.p->SetDescription(L"Rove Runtime | TechABJ | Offline viewer")) &&
            SUCCEEDED(link.p->SetIconLocation(icon.c_str(),0)),"shortcut");
    Com<IPersistStream> persist;
    Com<IStream> stream;
    require(SUCCEEDED(link.p->QueryInterface(IID_IPersistStream,reinterpret_cast<void**>(&persist.p))) &&
            SUCCEEDED(CreateStreamOnHGlobal(nullptr,TRUE,&stream.p)) &&
            SUCCEEDED(persist.p->Save(stream.p,TRUE)), "shortcut_save");
    STATSTG stat{};
    LARGE_INTEGER start{};
    require(SUCCEEDED(stream.p->Stat(&stat,STATFLAG_NONAME)) && stat.cbSize.QuadPart>0 &&
            stat.cbSize.QuadPart<=65536 && SUCCEEDED(stream.p->Seek(start,STREAM_SEEK_SET,nullptr)),
            "shortcut_size");
    Bytes bytes(static_cast<std::size_t>(stat.cbSize.QuadPart));
    ULONG received=0;
    require(SUCCEEDED(stream.p->Read(bytes.data(),static_cast<ULONG>(bytes.size()),&received)) &&
            received==bytes.size(),"shortcut_read");
    return bytes;
}

// A receipt binds the exact shortcut bytes to this installation and slot.
// No path from a receipt is ever interpreted. There is no recursive removal.
inline Bytes receipt(const Path& root, unsigned slot, const Bytes& bytes) {
    const auto tag = "rove-links/v1|" + std::to_string(slot) + "|" + root.u8string() + "|";
    Bytes input(tag.begin(),tag.end());
    input.insert(input.end(),bytes.begin(),bytes.end());
    BCRYPT_ALG_HANDLE alg=nullptr;
    require(BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,nullptr,0)>=0,"shortcut_digest");
    std::array<unsigned char,32> hash{};
    const auto rc=BCryptHash(alg,nullptr,0,input.data(),static_cast<ULONG>(input.size()),
                             hash.data(),static_cast<ULONG>(hash.size()));
    BCryptCloseAlgorithmProvider(alg,0);
    require(rc>=0,"shortcut_digest");
    Bytes marker{'R','V','L','1'};
    marker.insert(marker.end(),hash.begin(),hash.end());
    return marker;
}

class LockedFile {
    Handle file;
    bool fresh = false, keep = false;
    void remove_self() noexcept {
        FILE_DISPOSITION_INFO info{TRUE};
        SetFileInformationByHandle(file.h, FileDispositionInfo, &info, sizeof(info));
    }
public:
    LockedFile(const Path& path, bool create) : fresh(create) {
        require(local(path),"shortcut_location");
        file.h=CreateFileW(path.c_str(),GENERIC_READ|GENERIC_WRITE|DELETE,0,nullptr,
                           create ? CREATE_NEW : OPEN_EXISTING,
                           FILE_ATTRIBUTE_NORMAL|FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
        require(static_cast<bool>(file),"shortcut_busy");
        BY_HANDLE_FILE_INFORMATION info{};
        require(GetFileInformationByHandle(file.h,&info)!=FALSE && info.nNumberOfLinks==1 &&
                !(info.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)),
                "shortcut_unknown");
        if (!create) {
            // An added stream is user data too. Fail closed if streams cannot be inspected.
            alignas(FILE_STREAM_INFO) unsigned char raw[4096]{};
            require(GetFileInformationByHandleEx(file.h,FileStreamInfo,raw,sizeof(raw))!=FALSE &&
                    reinterpret_cast<FILE_STREAM_INFO*>(raw)->NextEntryOffset==0,
                    "shortcut_streams");
        }
    }
    ~LockedFile() { if (fresh && !keep) remove_self(); }
    void commit() noexcept { keep=true; }
    void erase() {
        FILE_DISPOSITION_INFO info{TRUE};
        require(SetFileInformationByHandle(file.h,FileDispositionInfo,&info,sizeof(info))!=FALSE,
                "shortcut_delete");
    }
    Bytes read() const {
        LARGE_INTEGER size{};
        require(GetFileSizeEx(file.h,&size) && size.QuadPart>0 && size.QuadPart<=65536,"shortcut_size");
        Bytes bytes(static_cast<std::size_t>(size.QuadPart));
        DWORD n=0;
        require(ReadFile(file.h,bytes.data(),static_cast<DWORD>(bytes.size()),&n,nullptr) &&
                n==bytes.size(),"shortcut_read");
        return bytes;
    }
    void write(const Bytes& bytes) {
        DWORD n=0;
        LARGE_INTEGER zero{};
        require(SetFilePointerEx(file.h,zero,nullptr,FILE_BEGIN) &&
                WriteFile(file.h,bytes.data(),static_cast<DWORD>(bytes.size()),&n,nullptr) &&
                n==bytes.size() && SetEndOfFile(file.h) && FlushFileBuffers(file.h),"shortcut_write");
    }
};

inline bool sync_one(const Context& ctx, const Path& root, const Path& metadata,
                     unsigned slot, bool opt_in, bool remove, const Bytes& replacement) {
    const Path marker=metadata/(Str(names.at(slot))+L".owner");
    require(local(marker),"shortcut_location");
    const bool owned=fs::exists(marker);
    if (!owned && (!opt_in || remove)) return false;
    const auto location=shell_location(ctx,slot);
    const auto destination=location/L"Rove Runtime.lnk";
    require(local(location) && local(destination) && fs::is_directory(location),"shortcut_location");

    if (owned) {
        LockedFile state(marker,false);
        const auto old_digest=state.read();
        require(old_digest.size()==36 && std::memcmp(old_digest.data(),"RVL1",4)==0,
                "shortcut_unknown");
        // A user may deliberately delete a shortcut. Don't recreate it on an update.
        if (!fs::exists(destination)) {
            throw std::runtime_error("shortcut_missing");
        } else {
            LockedFile link(destination,false);
            const auto old=link.read();
            require(receipt(root,slot,old)==old_digest,"shortcut_changed");
            if (remove) { link.erase(); state.erase(); return true; }
            if (old==replacement) return false;
            const auto digest=receipt(root,slot,replacement);
            try {
                link.write(replacement);
                state.write(digest);
            } catch (...) {
                // Best effort restoration under the same exclusive handles.
                // After interruption a mismatch is preserved for manual review.
                link.write(old);
                state.write(old_digest);
                throw;
            }
            return true;
        }
    }
    if (!fs::exists(metadata)) require(fs::create_directory(metadata),"shortcut_metadata");
    LockedFile state(marker,true);
    LockedFile link(destination,true);
    link.write(replacement);
    state.write(receipt(root,slot,replacement));
    state.commit();
    link.commit();
    return true;
}

inline void integrate(const Context& ctx, const Path& root, Action action,
                      const std::array<bool,3>& selected, Report& report) {
    const auto metadata=root/L".rove-windows";
    const bool remove=action==Action::uninstall || action==Action::remove_links;
    require(local(metadata),"shortcut_location");
    const bool previously_managed=fs::exists(metadata);
    if (!previously_managed && (remove || std::none_of(selected.begin(),selected.end(),
                                          [](bool value) { return value; }))) return;
    Apartment apt;
    require(SUCCEEDED(apt.result),"shortcut_com");
    Bytes data;
    if (!remove) {
        require(!report.current.empty(),"missing_version");
        const auto current=root/L"versions"/report.current;
        data=shortcut_bytes(current/L"site"/L"index.html",current/L"bin"/L"rove-runtime.exe");
    }
    for (unsigned i=0;i<3;++i) {
        try {
            if (sync_one(ctx,root,metadata,i,selected[i],remove,data)) ++report.changed;
        } catch (const std::exception&) { ++report.warnings; }
    }
    // Only remove this application's empty metadata folder. Never remove the user root.
    if ((report.changed || !previously_managed) && fs::exists(metadata) &&
        local(metadata) && fs::is_directory(metadata) && fs::is_empty(metadata))
        RemoveDirectoryW(metadata.c_str());
}
inline Report execute(const Context& ctx, Action action, const Path& root,
                      const std::array<bool,3>& selected) {
    Report r;
    try {
        r=manager(ctx,action,root);
        if (!r.ok || action==Action::verify || action==Action::status) return r;
        try {
            if (action!=Action::remove_links && action!=Action::uninstall &&
                (selected[0] || selected[1] || selected[2] ||
                 (local(root/L".rove-windows") && fs::exists(root/L".rove-windows")))) {
                const auto verified=manager(ctx,Action::verify,root);
                require(verified.ok && !verified.removing && !r.current.empty() && verified.current==r.current,
                        "active_verification");
            }
            integrate(ctx,root,action,selected,r);
        } catch (const std::exception&) { ++r.warnings; }
    } catch (const std::exception&) {
        r.ok=false;
        r.error=L"manager_unavailable_or_invalid";
    }
    return r;
}
} // namespace setup
