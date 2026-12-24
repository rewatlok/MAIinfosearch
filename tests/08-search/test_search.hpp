#include "../check.hpp"

void expect_query(
    Index& ix,
    const char* q,
    std::initializer_list<int> expected
) {
    auto hits = eval_query(&ix, q);
    const bool same_count =
        hits.n == static_cast<int>(expected.size());
    const bool same_ids =
        hits.n == 0 ||
        std::equal(expected.begin(), expected.end(), hits.v);
    veci_free(&hits);
    check(same_count, string("неверное число документов: ") + q);
    check(same_ids, string("неверные номера документов: ") + q);
}

void search() {
    FixtureIndex fixture;
    Index& ix = fixture.ix;

    expect_query(ix, "института", {0, 1});
    expect_query(ix, "институт !автомобиль", {0});
    expect_query(ix, "(красный || жёлтый) автомобиль", {1, 2});
    expect_query(ix, "руки || красный && жёлтый", {3, 4});
    expect_query(ix, "руки && !руки", {});
    expect_query(ix, "!руки", {0, 1, 2});
    expect_query(ix, "несуществующий", {});
    expect_query(ix, "(институт", {});
    expect_query(ix, "", {});

    expect_query(ix, "московский авиационный", {0});
    expect_query(ix, "(красный || желтый) автомобиль", {1, 2});
    expect_query(ix, "руки !ноги", {4});
    expect_query(ix, "красный && желтый", {});
    expect_query(ix, "красный    автомобиль", {1});
    expect_query(ix, "московский авиационный институт", {0});
    expect_query(ix, "автомобиль && институт", {1});
    expect_query(ix, "человек || врач", {3, 4});
}
