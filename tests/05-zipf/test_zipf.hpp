#include "../check.hpp"

void zipf() {
    std::ifstream in("tests/05-zipf/05-2-tablica-cipfa.csv");
    string line;
    check(
        std::getline(in, line) && line == "rank,freq,zipf",
        "заголовок CSV Ципфа"
    );

    int rank = 0;
    int total = 0;
    while (std::getline(in, line)) {
        const auto f = split(line, ',');
        ++rank;
        check(f.size() == 3, "в строке CSV должно быть три поля");
        check(std::stoi(f[0]) == rank, "ранги Ципфа");

        const int freq = std::stoi(f[1]);
        const int expected = rank <= 3 ? 2 : 1;
        check(
            freq == expected,
            "частота на ранге " + std::to_string(rank)
        );

        const double model = 2.0 / rank;
        const double got = std::stod(f[2]);
        check(
            std::abs(got - model) <= 0.000051,
            "C/r на ранге " + std::to_string(rank)
        );
        total += freq;
        if (rank == 3) {
            std::cout << "  Ранг 3: в корпусе " << freq
                      << ", по Ципфу 2/3 = " << f[2] << '\n';
        }
    }

    check(in.eof(), "CSV прочитан не до конца");
    check(rank == 17, "ожидались 17 основ");
    check(total == 20, "ожидались 20 вхождений");

    std::ifstream svg("tests/05-zipf/05-3-grafik-cipfa.svg");
    const string plot{
        std::istreambuf_iterator<char>(svg),
        {}
    };
    check(
        plot.find("<polyline") != string::npos,
        "на графике нет кривой корпуса"
    );
    check(
        plot.find("stroke-dasharray=") != string::npos,
        "на графике нет кривой модели"
    );
}
