// SPDX-License-Identifier: MIT
#pragma once
#include <algorithm>
#include <stdexcept>
#include <string>

namespace rove::platform {
// Purely lexical check. Deliberately test on all platforms without attempting
// to open or query any device. The working directory and mount points are trusted.
inline bool windows_file_name(std::string path) {
    if (path.empty() || path.find('\0') != std::string::npos) return false;
    std::replace(path.begin(), path.end(), '\\', '/');
    if (path.rfind("//",0) == 0) return false;
    if (path.size() >= 2 && path[1] == ':') {
        const auto c = path[0];
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) ||
            path.size() < 3 || path[2] != '/') return false;
        path.erase(0,2);
    }
    if (path.find(':') != std::string::npos) return false;
    std::size_t begin = 0;
    do {
        const auto end = path.find('/',begin);
        auto name = path.substr(begin,end-begin);
        if (const auto dot = name.find('.'); dot != std::string::npos) name.resize(dot);
        while (!name.empty() && name.back() == ' ') name.pop_back();
        for (auto& c : name) if (c >= 'a' && c <= 'z') c = static_cast<char>(c-'a'+'A');
        if (name=="CON" || name=="PRN" || name=="AUX" || name=="NUL" || name=="CLOCK$" ||
            name=="CONIN$" || name=="CONOUT$") return false;
        if (name.rfind("LPT",0)==0 || name.rfind("COM",0)==0) {
            const auto n = name.substr(3);
            if ((n.size()==1 && n[0]>='0' && n[0]<='9') ||
                n=="\xc2\xb9" || n=="\xc2\xb2" || n=="\xc2\xb3") return false;
        }
        if (end == std::string::npos) break;
        begin = end+1;
    } while (begin < path.size());
    return true;
}
inline void require_local_path(const std::string& path) {
#ifdef _WIN32
    if (!windows_file_name(path)) throw std::invalid_argument("local_file_required");
#else
    if (path.empty() || path.find('\0') != std::string::npos)
        throw std::invalid_argument("local_file_required");
#endif
}
} // namespace rove::platform
