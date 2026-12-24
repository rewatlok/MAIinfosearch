#include "../check.hpp"

void collect_token(void* ctx, const char* word) {
    static_cast<Words*>(ctx)->emplace_back(word);
}

Words tokens(const string& input) {
    Words actual;
    for_each_token(input.c_str(), &actual, collect_token);
    return actual;
}

void expect_tokens(const string& input, const Words& expected) {
    const auto actual = tokens(input);
    check(actual == expected, "токены: " + input);
}

void tokenizer() {
    const string input = "Ёж--ёж, Санкт-Петербург 1812";
    const auto actual = tokens(input);
    const Words expected = {
        "еж",
        "еж",
        "санкт",
        "петербург",
        "1812"
    };
    check(actual == expected, "токены: " + input);

    std::cout << "  " << input << " ->";
    for (const auto& word : actual) {
        std::cout << " [" << word << "]";
    }
    std::cout << '\n';

    check(tokens("").empty(), "пустая строка не даёт токенов");
    check(
        tokens("— ,\n!!!").empty(),
        "разделители не дают пустых токенов"
    );
    expect_tokens("A1\tЯ2\n3,5", Words{"a1", "я2", "3", "5"});
    expect_tokens(
        string(200, 'A') + " Ё",
        Words{string(180, 'a'), "е"}
    );
    expect_tokens(
        "Иван III, 1497 год",
        Words{"иван", "iii", "1497", "год"}
    );
    expect_tokens("Т-34 и Т34", Words{"т", "34", "и", "т34"});
    expect_tokens("2,8--3,5 м", Words{"2", "8", "3", "5", "м"});
    expect_tokens("Москва", Words{"москва"});
    check(
        tokens("год").front().size() == 6,
        "русская буква занимает два байта UTF-8"
    );
}
