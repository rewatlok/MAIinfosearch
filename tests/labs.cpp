#include "../src/00-obshchee.h"
#include <windows.h>
#include <winsqlite/winsqlite3.h>
#include <algorithm>
#include <cmath>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <memory>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {
using std::string;
using Words = std::vector<string>;

#include "check.hpp"
#include "01-corpus/test_corpus.hpp"
#include "02-robot/test_robot.hpp"
#include "03-tokens/test_tokens.hpp"
#include "04-stemming/test_stemming.hpp"
#include "05-zipf/test_zipf.hpp"
#include "07-index/test_index.hpp"
#include "08-search/test_search.hpp"

}

int main(int argc, char** argv) {
    const UINT old_cp = GetConsoleOutputCP();
    if (old_cp) {
        SetConsoleOutputCP(CP_UTF8);
    }
    struct Test {
        const char* name;
        void (*run)();
    };
    int failed = 0;
    int total = 0;
    for (const Test t : {
             Test{"01 Корпус", corpus},
             {"02 Снимки робота", robot},
             {"03 Токенизация", tokenizer},
             {"04 Стемминг", stemming},
             {"05 Закон Ципфа", zipf},
             {"07 Булев индекс", postings},
             {"08 Булев поиск", search}}) {
        if (argc > 1 && string(t.name, 2) != argv[1]) {
            continue;
        }
        ++total;
        std::cout << "[ЛР " << t.name << "]\n";
        try {
            t.run();
            std::cout << "  OK\n";
        } catch (const std::exception& e) {
            ++failed;
            std::cerr << "  FAIL: " << e.what() << '\n';
        }
    }
    std::cout << "C++: " << total - failed << "/" << total
              << "\n" << std::flush;
    if (old_cp) {
        SetConsoleOutputCP(old_cp);
    }
    return !total || failed ? 1 : 0;
}
