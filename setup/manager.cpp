// SPDX-License-Identifier: MIT
#include "manager.hpp"
#include <iostream>

// One ASCII object even on malformed input or an OS error. User-controlled
// paths, exception text and package data never become diagnostic strings.
#ifdef _WIN32
int wmain(int argc,wchar_t** argv)
#else
int main(int argc,char** argv)
#endif
{
    using namespace rove::setup;
    Result result;
    const char* error="";
    try {
        require(argc==4 || argc==6,"usage");
        const auto action=Path(argv[1]).u8string();
        const bool source_needed=action=="install" || action=="update";
        require(source_needed || action=="verify" || action=="status" ||
                action=="rollback" || action=="uninstall","usage");
        require(argc==(source_needed ? 6 : 4),"usage");
        Path root,source;
        for (int i=2;i<argc;i+=2) {
            Path option(argv[i]), value(argv[i+1]);
            require(!value.empty() && value.u8string().compare(0,2,"--")!=0,"usage");
            if (option=="--root" && root.empty()) root=value;
            else if (option=="--source" && source.empty() && source_needed) source=value;
            else throw Error{"usage"};
        }
        require(!root.empty() && (!source_needed || !source.empty()),"usage");
        Manager(result).run(action,root,source);
    } catch (Error e) {
        error=e.code;
    } catch (...) {
        error="io_error";
    }
    const auto& state=result.state;
    std::cout << "{\"ok\":" << (*error ? "false" : "true")
              << ",\"current\":\"" << state.current
              << "\",\"previous\":\"" << state.previous
              << "\",\"error\":\"" << error
              << "\",\"preserved\":" << result.preserved
              << ",\"pending\":\"" << state.pending
              << "\",\"removing\":" << (state.removing ? "true" : "false")
              << ",\"contact\":\"TechABJ <zeruik@qq.com>\"}\n";
    return *error ? 1 : 0;
}
