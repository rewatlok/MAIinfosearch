#include "../check.hpp"

string column_text(sqlite3_stmt* row, int index) {
    const auto* p = sqlite3_column_text(row, index);
    if (!p) {
        return string();
    }
    return string(reinterpret_cast<const char*>(p));
}

void robot() {
    sqlite3* raw = nullptr;
    const int opened = sqlite3_open_v2(
        "robot/snapshots.sqlite3",
        &raw,
        SQLITE_OPEN_READONLY,
        nullptr
    );
    std::unique_ptr<sqlite3, decltype(&sqlite3_close)> db(
        raw,
        sqlite3_close
    );
    check(opened == SQLITE_OK, "не удалось открыть снимки");

    const char* sql =
        "SELECT q.host, length(d.html), q.http_status, q.result, "
        "d.fetched_at < q.checked_at, d.source, d.sha256, "
        "d.fetched_at, d.url, d.final_url, d.content_type "
        "FROM documents d JOIN queue q USING(url) "
        "ORDER BY q.host";
    sqlite3_stmt* statement = nullptr;
    const int prepared = sqlite3_prepare_v2(
        db.get(),
        sql,
        -1,
        &statement,
        nullptr
    );
    check(prepared == SQLITE_OK, "схема снимков");
    std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> rows(
        statement,
        sqlite3_finalize
    );

    struct Expect {
        const char* host;
        const char* source;
        const char* url;
        const char* sha256;
        int bytes;
        int status;
        const char* result;
        const char* note;
    };
    const Expect items[] = {
        {
            "hrono.ru",
            "Хронос",
            "http://hrono.ru/libris/lib_we/6vov102.php",
            "d02d55b280eb02b629dd73476d340d7626"
            "b783b660678d05a72f95aa511e8bf1",
            52127,
            200,
            "same-digest",
            "повторный ответ 200, HTML не изменился"
        },
        {
            "ru.wikipedia.org",
            "Википедия",
            "https://ru.wikipedia.org/wiki/"
            "%D0%A2%D1%83%D1%82%D0%BC%D0%BE%D1%81_II",
            "ed70773170e3314acb2330aceb9ff380e9"
            "41fbdbe9a46e106c40ca03290b62e7",
            405939,
            304,
            "not-modified",
            "повторный ответ 304"
        }
    };

    for (const auto& item : items) {
        check(sqlite3_step(rows.get()) == SQLITE_ROW, "нет снимка");
        sqlite3_stmt* row = rows.get();

        check(column_text(row, 0) == item.host, "хост снимка");
        check(sqlite3_column_int(row, 1) == item.bytes, "размер HTML");
        check(
            sqlite3_column_int(row, 2) == item.status,
            "код повторного ответа"
        );
        check(
            column_text(row, 3) == item.result,
            "результат повторного обхода"
        );
        check(
            sqlite3_column_int(row, 4) == 1,
            "снимок должен остаться прежним"
        );
        check(column_text(row, 5) == item.source, "имя источника");
        check(column_text(row, 6) == item.sha256, "SHA-256 HTML");
        check(sqlite3_column_int64(row, 7) > 0, "время снимка");
        check(column_text(row, 8) == item.url, "адрес снимка");
        check(
            column_text(row, 9) == item.url,
            "конечный адрес совпадает с исходным"
        );
        check(
            column_text(row, 10).rfind("text/html", 0) == 0,
            "тип содержимого"
        );
        std::cout << "  " << item.host << ": " << item.bytes
                  << " байт HTML, " << item.note << "\n";
    }
    check(
        sqlite3_step(rows.get()) == SQLITE_DONE,
        "лишняя запись или ошибка чтения"
    );
}
