#include "../check.hpp"

void stemming() {
    struct Example {
        const char* word;
        const char* stem;
    };
    const Example examples[] = {
        {"институт", "институт"},
        {"института", "институт"},
        {"слонов", "слон"},
        {"бивень", "бивен"},
        {"бивни", "бивн"},
        {"ёж", "еж"},
        {"дом", "дом"},
        {"AБВами", "aбвами"},
        {"1861", "1861"}
    };

    for (const Example& e : examples) {
        char actual[256]{};
        stem_token(e.word, actual);
        const string message =
            string(e.word) + ": ожидалось " + e.stem +
            ", получено " + actual;
        check(actual == string(e.stem), message);
        std::cout << "  " << e.word << " -> " << actual << '\n';
    }
}
