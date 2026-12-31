// SPDX-License-Identifier: MIT
#include <rove/rn1_order.hpp>
#include <iostream>
#include <locale>
#include <string>
#include <type_traits>

// Only the fixed test vectors use this input format. It is not an RN1 decoder.
using namespace rove::rn1_order::v1;
static_assert(!std::is_copy_constructible_v<Source> && !std::is_move_constructible_v<Source>);

std::optional<Tick> tick(const std::string& text) {
    if (text == "?") return std::nullopt;
    return std::stoull(text);
}

// Only in this disposable child. Trigger a known failure after the underlying
// route has already consumed its sequence. The writer never changes the locale.
struct Grouped : std::numpunct<char> {
    char do_thousands_sep() const override { return ','; }
    std::string do_grouping() const override { return "\3"; }
};

int grouped() {
    Source writer;
    rove::graph::v1::Route<3> original("/lab/batch");
    original.transition(rove::State::active);
    const auto old = std::locale::global(std::locale(std::locale::classic(), new Grouped));
    const auto raw = original.sample(100, 8000100, 41);
    const auto first = writer.offer<3>(100, 8000100, 41);
    std::locale::global(old);
    const auto next = writer.offer<3>(8000200, 8000300, 42);
    std::cout << raw << '\n' << label(first.status) << '\t' << first.row << '\n'
              << label(next.status) << '\t' << next.row << '\n';
    return std::cout ? 0 : 2;
}

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--grouped") return grouped();
    if (argc != 1) return 2;
    Source source;
    std::cout << contract << '\n';
    std::string c, v;
    int kind, value;
    while (std::cin >> kind >> c >> v >> value) {
        const auto capture = tick(c), visible = tick(v);
        Offer result{Status::closed};
        switch (kind) {
        case 1: result = source.offer<1>(capture, visible, value); break;
        case 2: result = source.offer<2>(capture, visible, value); break;
        case 3: result = source.offer<3>(capture, visible, value); break;
        default: return 2;
        }
        std::cout << label(result.status) << '\t' << result.row << '\n';
    }
    if (!std::cin.eof()) return 2;
    source.close();
    const auto refused = source.offer<3>(rove::max_time, rove::max_time, 1);
    std::cout << label(refused.status) << '\t' << refused.row << '\n';
    return std::cout ? 0 : 2;
}
