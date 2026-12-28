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
