// SPDX-License-Identifier: MIT
// Fixed local temperature callback. No actions or device access.
#include <iostream>
#include <string>
#include <cstdlib>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main() {
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY)<0 || _setmode(_fileno(stdout), _O_BINARY)<0) return 2;
#endif
    char buf[128]{};
    if (!std::cin.getline(buf,sizeof buf)) return 2;
    const std::string hello(buf,static_cast<std::size_t>(std::cin.gcount()-1));
    const auto sid=hello.substr(0,32);
    if (sid.size()!=32 || sid.find_first_not_of("0123456789abcdef")!=std::string::npos) return 2;
    const bool second=hello==sid+" 2 0" || hello==sid+" 2 1";
    if (!second && hello!=sid+" 1 0" && hello!=sid+" 1 1") return 2;
    const bool receipts=hello.back()=='1';
    std::cout<<"READY "<<hello<<std::endl;
    int sum=0;
    for (int n=second ? 5 : 1; n<=(second ? 6 : 2); ++n) {
        if (!std::cin.getline(buf,sizeof buf)) return 3;
        const auto key=sid+(second ? " 2 " : " 1 ")+std::to_string(n);
        const int value=21000+100*(n-1);
        if (std::string(buf,static_cast<std::size_t>(std::cin.gcount()-1))!=key+" "+std::to_string(value)) return 4;
        std::cout<<"ENTER "<<key<<std::endl;
        if (n==2) std::_Exit(37);
        sum+=value;
        if (receipts) std::cout<<"DONE "<<key<<" "<<sum<<std::endl;
    }
    return std::cin.peek()==EOF ? 0 : 5;
}
