#include "../check.hpp"

bool corpus_name(const string& name, char prefix) {
    if (name.size() != 14) {
        return false;
    }
    if (name[0] != prefix) {
        return false;
    }
    if (name.substr(10) != ".txt") {
        return false;
    }
    for (int i = 1; i <= 9; ++i) {
        if (name[i] < '0' || name[i] > '9') {
            return false;
        }
    }
    return true;
}

bool hex64(const string& text) {
    if (text.size() != 64) {
        return false;
    }
    for (char c : text) {
        const bool digit = c >= '0' && c <= '9';
        const bool letter = c >= 'a' && c <= 'f';
        if (!digit && !letter) {
            return false;
        }
    }
    return true;
}

bool starts_with(const string& text, const char* prefix) {
    return text.rfind(prefix, 0) == 0;
}

void corpus() {
    std::ifstream in(
        "tests/01-corpus/out/01-1-spisok-dokumentov.tsv"
    );
    string line;
    const string header =
        "filename\twords\tbytes\tsha256\ttitle\turl";
    check(
        std::getline(in, line) && line == header,
        "заголовок манифеста"
    );

    int wiki = 0;
    int hrono = 0;
    std::set<string> names;
    std::set<string> titles;
    std::set<string> urls;
    std::set<string> hashes;

    while (std::getline(in, line)) {
        const auto f = split(line, '\t');
        check(f.size() == 6, "в строке должно быть шесть полей");
        check(!f[0].empty(), "пустое имя файла");
        check(!f[4].empty(), "пустой заголовок: " + f[0]);
        check(!f[5].empty(), "пустой адрес: " + f[0]);
        check(std::stoi(f[1]) >= 2000, "короткая статья: " + f[0]);
        check(std::stoi(f[2]) > 0, "нулевой размер: " + f[0]);
        check(hex64(f[3]), "неверный хеш: " + f[0]);
        check(names.insert(f[0]).second, "повтор имени: " + f[0]);
        check(titles.insert(f[4]).second, "повтор заголовка: " + f[0]);
        check(urls.insert(f[5]).second, "повтор адреса: " + f[0]);
        check(hashes.insert(f[3]).second, "повтор текста: " + f[0]);

        const bool wiki_url = starts_with(
            f[5],
            "https://ru.wikipedia.org/wiki/"
        );
        const bool hrono_url =
            starts_with(f[5], "http://hrono.ru/") ||
            starts_with(f[5], "https://hrono.ru/") ||
            starts_with(f[5], "http://www.hrono.ru/") ||
            starts_with(f[5], "https://www.hrono.ru/");
        check(wiki_url || hrono_url, "чужой источник: " + f[5]);
        if (wiki_url) {
            check(corpus_name(f[0], 'p'), "имя Википедии: " + f[0]);
            ++wiki;
        } else {
            check(corpus_name(f[0], 'h'), "имя Хроноса: " + f[0]);
            ++hrono;
        }
    }

    const int total = wiki + hrono;
    check(in.eof(), "манифест прочитан не до конца");
    check(wiki == 27694, "число статей Википедии");
    check(hrono == 7343, "число страниц Хроноса");
    check(total == 35037, "общее число документов");
    check(total >= 30000, "корпус меньше 30 000 документов");
    check(5 * hrono >= total, "доля Хроноса меньше 20%");
    check(5 * wiki >= total, "доля Википедии меньше 20%");

    const double share = 100.0 * hrono / total;
    std::cout << "  Хронос: " << hrono << " / " << total << " = "
              << std::fixed << std::setprecision(2) << share
              << "% (порог 20%)\n";
}
