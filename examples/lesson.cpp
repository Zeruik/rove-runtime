// SPDX-License-Identifier: MIT
// Run in a trusted, writable teaching directory. All readings are synthetic.
#include <rove/wire.hpp>
#include <filesystem>
#include <fstream>
#include <iostream>
#ifdef _WIN32
#include <windows.h>
#endif

static bool safe_input(const char* file) {
    namespace fs = std::filesystem;
    std::error_code ec;
#ifdef _WIN32
    for (const char* path : {"lesson-data", file}) {
        const auto attributes = GetFileAttributesA(path);
        if (attributes == INVALID_FILE_ATTRIBUTES || (attributes & FILE_ATTRIBUTE_REPARSE_POINT))
            return false;
    }
#endif
    return fs::is_directory(fs::symlink_status("lesson-data", ec)) &&
           fs::is_regular_file(fs::symlink_status(file, ec)) &&
           fs::hard_link_count(file, ec) == 1 && fs::file_size(file, ec) <= 16 + 100000*48;
}

int main(int argc, char** argv) {
    using namespace rove;
    try {
        const std::string mode = argc == 2 ? argv[1] : "";
        if (mode != "record" && mode != "replay") {
            std::cerr << "usage: lesson record | lesson replay\n";
            return 2;
        }
        const char* file = "lesson-data/temperature.rvr";
        std::vector<Temperature> samples;
        if (mode == "replay") {
            if (!safe_input(file)) throw std::runtime_error("record_unavailable");
            std::ifstream input(file, std::ios::binary);
            if (!input) throw std::runtime_error("record_unavailable");
            samples = wire::read_record(input); // validate the whole stream first
        } else {
            for (std::uint64_t i = 1; i <= 30; ++i)
                samples.push_back({i, i*1000000000ULL + 250000000ULL,
                                   18.0 + (i*7 % 60)/8.0, 0.0});
        }

        Runtime lab;
        const auto source = lab.add_node("/lesson/source");
        const auto display = lab.add_node("/lesson/display");
        const auto topic = lab.advertise(source, "/lesson/temperature");
        const auto reader = lab.subscribe(display, "/lesson/temperature", 1, Overflow::reject);
        lab.transition(source, State::active);
        lab.transition(display, State::active);
        std::vector<Temperature> received;
        for (const auto& sample : samples) {
            if (lab.publish(topic, sample) != Result::accepted)
                throw std::runtime_error("publish_failed");
            const auto observation = lab.take(reader);
            if (!observation) throw std::runtime_error("subscriber_empty");
            received.push_back(*observation);
        }
        lab.transition(source, State::closed);
        lab.transition(display, State::closed);

        if (mode == "record") {
            // Reserve a new directory. Never reuse or clean an existing one.
            std::error_code error;
            if (!std::filesystem::create_directory("lesson-data", error))
                throw std::runtime_error(error ? "directory_unavailable" : "lesson_exists");
            std::ofstream output;
            output.exceptions(std::ios::badbit | std::ios::failbit);
            output.open(file, std::ios::binary);
            auto write = [&](const auto& block) {
                output.write(reinterpret_cast<const char*>(block.data()), block.size());
            };
            write(wire::record_header(received.size()));
            for (const auto& observation : received)
                write(wire::encode(wire::Kind::temperature, observation));
            output.close();
        }
        std::cout << mode << " delivered=" << received.size()
                  << " first_ns=" << received.front().stamp_ns
                  << " last_ns=" << received.back().stamp_ns
                  << " last_C=" << received.back().celsius << '\n';
        return 0;
    } catch (const std::ios_base::failure&) {
        std::cerr << "record_write: preserve partial output and use a new folder\n";
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
    }
    return 1;
}
