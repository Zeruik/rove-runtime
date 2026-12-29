// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
#include <stdexcept>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <cerrno>
#include <fcntl.h>
#include <poll.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/eventfd.h>
#endif
#endif

namespace rove::delivery::v1 {
enum class Wake { ready, timeout, cancelled, failed };
struct WakeResult { Wake reason; std::uint64_t generation; };

// One waiter per group of inboxes. The OS object is only a doorbell.
// The generation persists across early pulses, coalescing and spurious wakes.
class WorkerSignal final {
    using U=std::uint64_t;
    using Clock=std::chrono::steady_clock;
    static constexpr U cancelled=U{1}<<62, failed=U{1}<<63, mask=cancelled-1;
    std::atomic<U> state{0};
#ifdef _WIN32
    HANDLE event=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    bool ring() noexcept { return SetEvent(event)!=0; }
    bool park(int ms) noexcept {
        const auto result=WaitForSingleObject(event,static_cast<DWORD>(ms));
        return result==WAIT_OBJECT_0 || result==WAIT_TIMEOUT;
    }
#else
    int input=-1,output=-1;
    bool ring() noexcept {
        const U one=1;
        ssize_t rc;
        do { rc=::write(output,&one,sizeof one); } while(rc<0 && errno==EINTR);
        return rc==static_cast<ssize_t>(sizeof one) || (rc<0 && errno==EAGAIN);
    }
    bool park(int ms) noexcept {
        pollfd item{input,POLLIN,0};
        int rc=::poll(&item,1,ms);
        if(rc<=0) return rc==0 || errno==EINTR;
        if(!(item.revents&POLLIN)) return false;
        U count{};
        const auto n=::read(input,&count,sizeof count);
        return n>0 || (n<0 && (errno==EINTR || errno==EAGAIN));
    }
#endif
    bool change(U terminal) noexcept {
        auto previous=state.load();
        const bool publishing=!terminal;
        for(;;) {
            if(previous&~mask) return false;
            if(!terminal && previous==mask) terminal=failed;
            const U next=terminal?(previous|terminal):previous+1;
            if(state.compare_exchange_weak(previous,next)) break;
        }
        if(ring()) return !publishing || !terminal;
        state.fetch_or(failed);
        return false;
    }
public:
    WorkerSignal() {
#ifdef _WIN32
        if(!event) throw std::runtime_error("worker_event");
#elif defined(__linux__)
        input=output=::eventfd(0,EFD_CLOEXEC|EFD_NONBLOCK);
        if(input<0) throw std::runtime_error("worker_event");
#else
        int fds[2];
        if(::pipe(fds)!=0) throw std::runtime_error("worker_pipe");
        input=fds[0];
        output=fds[1];
        for(int fd:fds) {
            if(::fcntl(fd,F_SETFD,FD_CLOEXEC)<0 || ::fcntl(fd,F_SETFL,O_NONBLOCK)<0) {
                ::close(input);
                ::close(output);
                throw std::runtime_error("worker_pipe_flags");
            }
        }
#endif
    }
    WorkerSignal(const WorkerSignal&)=delete;
    WorkerSignal& operator=(const WorkerSignal&)=delete;
    ~WorkerSignal() {
#ifdef _WIN32
        CloseHandle(event);
#else
        ::close(input);
        if(output!=input) ::close(output);
#endif
    }
    bool pulse() noexcept { return change(0); }
    bool cancel() noexcept { return change(cancelled); }
    bool fail() noexcept { return change(failed); }
    WakeResult wait_until(U seen,Clock::time_point deadline) noexcept {
        using namespace std::chrono;
        for(;;) {
            const auto s=state.load(),generation=s&mask;
            if((s&failed) || seen>generation) return {Wake::failed,generation};
            if(s&cancelled) return {Wake::cancelled,generation};
            if(generation!=seen) return {Wake::ready,generation};
            auto now=Clock::now();
            if(now>=deadline) return {Wake::timeout,generation};
            auto remaining=ceil<milliseconds>(deadline-now).count();
            if(!park(remaining>60000?60000:static_cast<int>(remaining))) {
                state.fetch_or(failed);
                return {Wake::failed,state.load()&mask};
            }
        }
    }
};
} // namespace rove::delivery::v1
