// SPDX-License-Identifier: MIT
// Separate test executable only. EOF cancels without continuing removal.
#include <iostream>
#include <cstdlib>
static void journal_pause(const char* phase) {
    std::cout << phase << std::endl;
    if (std::cin.get()!='+') std::_Exit(71);
}
#define ROVE_JOURNAL_TEST
#include "../setup/manager.cpp"

#ifdef ROVE_WRAP_STAT
// Linux test binary only. Inject a real errno at the journal lookup boundary.
static struct stat journal_id{};
static bool identified=false;
extern "C" ssize_t __real_read(int,void*,size_t);
extern "C" ssize_t __wrap_read(int fd,void* dst,size_t n) {
    struct stat item{};
    if (identified && ::fstat(fd,&item)==0 && item.st_dev==journal_id.st_dev &&
        item.st_ino==journal_id.st_ino) {
        errno=ENODATA;
        return -1;
    }
    return __real_read(fd,dst,n);
}
extern "C" int __real_fstatat(int,const char*,struct stat*,int);
extern "C" int __wrap_fstatat(int dir,const char* path,struct stat* out,int flags) {
    if (std::string(path)=="current" && std::getenv("ROVE_TEST_NODATA")) {
        errno=ENODATA;
        return -1;
    }
    const int result=__real_fstatat(dir,path,out,flags);
    if (!result && std::string(path)=="current" && std::getenv("ROVE_TEST_READ_NODATA")) {
        journal_id=*out;
        identified=true;
    }
    return result;
}
#endif
