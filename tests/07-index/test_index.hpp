#include "../check.hpp"

void expect_docs(
    Index& ix,
    const char* term,
    std::initializer_list<int> expected
) {
    const int* slot = map_get(&ix.map, term, 0);
    const bool found =
        slot && *slot >= 0 && *slot < ix.term_n;
    check(found, string("нет основы ") + term);

    const auto& posting = ix.terms[*slot];
    const bool same =
        posting.n == static_cast<int>(expected.size()) &&
        std::equal(expected.begin(), expected.end(), posting.docs);
    check(same, string("документы для ") + term);
}

void postings() {
    FixtureIndex fixture;
    Index& ix = fixture.ix;
    check(ix.doc_n == 5, "число документов");
    check(ix.term_n == 17, "размер словаря");

    check(
        string(ix.docs[0].title) == "Московский авиационный институт",
        "заголовок первого документа"
    );
    check(
        string(ix.docs[0].url) == "https://example.test/a1",
        "адрес первого документа"
    );
    check(
        string(ix.docs[4].title) == "Руки врача",
        "заголовок последнего документа"
    );
    for (int i = 0; i < ix.doc_n; ++i) {
        check(
            ix.docs[i].title && ix.docs[i].title[0],
            "пустой заголовок в прямом индексе"
        );
        check(
            ix.docs[i].url && ix.docs[i].url[0],
            "пустой адрес в прямом индексе"
        );
    }

    for (int i = 0; i < ix.term_n; ++i) {
        const auto& t = ix.terms[i];
        check(t.term && t.term[0], "пустая основа");
        check(t.n > 0, "пустой список документов");
        check(t.docs[0] >= 0, "номер документа меньше нуля");
        check(t.docs[t.n - 1] < ix.doc_n, "номер вне корпуса");

        const int* docs = t.docs;
        const int* end = t.docs + t.n;
        const bool ordered =
            std::adjacent_find(
                docs,
                end,
                std::greater_equal<int>()
            ) == end;
        check(ordered, "список не упорядочен или есть дубли");

        if (i > 0) {
            const int order = strcmp(ix.terms[i - 1].term, t.term);
            check(order < 0, "основы не упорядочены");
        }
        const int* slot = map_get(&ix.map, t.term, 0);
        check(slot && *slot == i, "словарь не указывает на основу");
    }

    expect_docs(ix, "институт", {0, 1});
    expect_docs(ix, "автомобил", {1, 2});
    expect_docs(ix, "рук", {3, 4});
    expect_docs(ix, "красн", {1});
    check(
        !map_get(&ix.map, "example", 0),
        "домен из метаданных попал в индекс"
    );
    check(
        !map_get(&ix.map, "test", 0),
        "слово из адреса попало в индекс"
    );
    check(
        !map_get(&ix.map, "https", 0),
        "схема адреса попала в индекс"
    );
}
