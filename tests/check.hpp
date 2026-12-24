#ifndef IR_TEST_CHECK_HPP
#define IR_TEST_CHECK_HPP

void check(bool ok, const string& message) {
    if (!ok) {
        throw std::runtime_error(message);
    }
}

Words split(const string& s, char delimiter) {
    std::istringstream input(s);
    Words fields;
    for (string field; std::getline(input, field, delimiter);) {
        fields.push_back(field);
    }
    return fields;
}

struct FixtureIndex {
    Index ix{};

    FixtureIndex() {
        const int loaded = load_index(
            "tests/07-index/idx",
            &ix
        );
        check(loaded != 0, "чтение тестового индекса");
    }

    ~FixtureIndex() {
        free_index(&ix);
    }

    FixtureIndex(const FixtureIndex&) = delete;
};

#endif
